from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import json
import asyncio
import base64
import uuid
from typing import Dict, List, Optional

from config import get_settings
from middleware.auth import APIKeyMiddleware, validate_api_key_websocket

# Load settings
settings = get_settings()

from models.schemas import (
    SessionStart,
    VoiceMessage,
    Question,
    SessionState,
    ExerciseConfig,
    AIVoiceConfig,
    ScoringCriteria,
    AIInstructions
)
from utils.error_handler import (
    VoiceAPIException,
    raise_missing_exercise_data,
    raise_template_not_found,
    raise_session_not_found,
    raise_agent_initialization_error,
    exception_handler,
    create_error_response,
    log_error
)
from agents.voice_agent import VoiceAgent, ConversationState
from agents.lesson_driven_voice_agent import LessonDrivenVoiceAgent, LessonConversationState
from services.speech_service import SpeechService
from services.storage_service import StorageService
from services.vad_service import VADService
from utils.question_parser import load_conversation_templates, template_to_questions

# --- Global State Management ---
# AudioBuffer class to track speech state per session
class AudioBuffer:
    """Enhanced audio buffer with VAD state tracking"""
    def __init__(self):
        self.chunks: List[bytes] = []
        self.is_speech_active: bool = False
        self.last_speech_time: float = 0.0
        self.silence_start_time: float = 0.0
        self.buffer_start_time: float = 0.0

# Store active agent sessions
active_sessions: Dict[str, ConversationState] = {}
# Buffer for incoming audio chunks per session with VAD state
active_audio_buffers: Dict[str, AudioBuffer] = {}
# --- End Global State Management ---

# --- VAD Configuration (from settings) ---
MIN_SILENCE_DURATION = settings.min_silence_duration
MAX_SILENCE_DURATION = settings.max_silence_duration
MIN_SPEECH_DURATION = settings.min_speech_duration
# --- End VAD Configuration ---


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle management for the FastAPI app"""
    # Startup
    print(f"Starting AI Voice Agent API ({settings.environment})...")
    if settings.is_production:
        print("Running in PRODUCTION mode")
    else:
        print("Running in DEVELOPMENT mode")
    yield
    # Shutdown
    print("Shutting down...")
    active_sessions.clear()
    active_audio_buffers.clear()


app = FastAPI(
    title="AI Voice Agent API",
    description="English learning voice agent with LangGraph",
    version="1.0.0",
    lifespan=lifespan
)

# API Key authentication middleware
app.add_middleware(APIKeyMiddleware)

# CORS middleware - origins from environment config
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*", "X-API-Key"],
)

# Add global exception handler for structured error responses
app.add_exception_handler(Exception, exception_handler)
app.add_exception_handler(VoiceAPIException, exception_handler)

# Initialize services
speech_service = SpeechService(
    elevenlabs_api_key=settings.elevenlabs_api_key,
    openai_api_key=settings.openai_api_key,
    voice_id=settings.elevenlabs_voice_id
)
storage_service = StorageService()

# Import GrammarService and create with settings
from services.grammar_service import GrammarService
grammar_service = GrammarService(openai_api_key=settings.openai_api_key)

# Initialize both agents (keeping original for backward compatibility)
agent = VoiceAgent(
    grammar_service=grammar_service,
    speech_service=speech_service,
    storage_service=storage_service
)

# New lesson-driven agent for strict JSON configuration
lesson_agent = LessonDrivenVoiceAgent(
    grammar_service=grammar_service,
    speech_service=speech_service,
    storage_service=storage_service
)
vad_service = VADService()

# --- VAD Helper Functions ---
async def process_audio_chunk(
    session_id: str,
    audio_chunk: bytes,
    websocket: WebSocket
):
    """
    Process incoming audio chunk with Silero VAD
    Implements:
    1. VAD detects speech → begin buffer
    2. Keep buffering while: VAD detects speech OR silence < 500ms
    3. Finalize when: VAD says silence AND silence > 450-800ms
    """
    import time

    if session_id not in active_audio_buffers:
        active_audio_buffers[session_id] = AudioBuffer()

    buffer = active_audio_buffers[session_id]
    current_time = time.time()

    # Detect speech in current chunk
    is_speech, confidence = vad_service.detect_speech_in_chunk(audio_chunk)

    print(f"[VAD] Session {session_id}: speech={is_speech}, confidence={confidence:.2f}")

    # State machine logic
    if is_speech:
        # SPEECH DETECTED
        if not buffer.is_speech_active:
            # Speech just started
            print(f"[VAD] Speech started for {session_id}")
            buffer.is_speech_active = True
            buffer.buffer_start_time = current_time
            buffer.chunks = []  # Start fresh buffer

        # Update last speech time
        buffer.last_speech_time = current_time
        buffer.silence_start_time = 0.0  # Reset silence timer

        # Add chunk to buffer
        buffer.chunks.append(audio_chunk)

    else:
        # SILENCE DETECTED
        if buffer.is_speech_active:
            # We're in an active speech session but got silence

            if buffer.silence_start_time == 0.0:
                # Silence just started
                buffer.silence_start_time = current_time
                # Still add chunk (might be brief pause)
                buffer.chunks.append(audio_chunk)
            else:
                # Ongoing silence
                silence_duration = current_time - buffer.silence_start_time

                if silence_duration < MIN_SILENCE_DURATION:
                    # Short silence - keep buffering (might be breath pause)
                    buffer.chunks.append(audio_chunk)

                elif MIN_SILENCE_DURATION <= silence_duration <= MAX_SILENCE_DURATION:
                    # Optimal silence range - finalize utterance
                    print(f"[VAD] Finalizing utterance for {session_id} after {silence_duration:.2f}s silence")
                    await finalize_utterance(session_id, websocket)

                else:
                    # Exceeded max silence - force finalize
                    print(f"[VAD] Force finalizing for {session_id} (silence > {MAX_SILENCE_DURATION}s)")
                    await finalize_utterance(session_id, websocket)


async def finalize_utterance(session_id: str, websocket: WebSocket):
    """Finalize and process the complete utterance"""
    if session_id not in active_audio_buffers:
        return

    buffer = active_audio_buffers[session_id]

    if not buffer.chunks:
        print(f"[VAD] No audio to process for {session_id}")
        buffer.is_speech_active = False
        vad_service.reset_states()
        return

    # Check minimum speech duration
    import time
    speech_duration = time.time() - buffer.buffer_start_time
    if speech_duration < MIN_SPEECH_DURATION:
        print(f"[VAD] Speech too short ({speech_duration:.2f}s), ignoring")
        buffer.chunks = []
        buffer.is_speech_active = False
        vad_service.reset_states()
        return

    print(f"[VAD] Processing {len(buffer.chunks)} chunks for {session_id}")

    # Combine WAV chunks properly (skip headers except first one)
    # Each WAV chunk has a 44-byte header
    if len(buffer.chunks) == 1:
        full_audio = buffer.chunks[0]
    else:
        # Take the first chunk with its header
        full_audio = bytearray(buffer.chunks[0])
        # For remaining chunks, skip the 44-byte WAV header and append only PCM data
        for chunk in buffer.chunks[1:]:
            if len(chunk) > 44:
                full_audio.extend(chunk[44:])  # Skip WAV header

        # Update WAV header with correct file sizes
        import struct
        data_size = len(full_audio) - 44  # Size of PCM data
        file_size = len(full_audio) - 8   # Size for RIFF chunk

        # Update RIFF chunk size (bytes 4-7)
        struct.pack_into('<I', full_audio, 4, file_size)
        # Update data chunk size (bytes 40-43)
        struct.pack_into('<I', full_audio, 40, data_size)

        full_audio = bytes(full_audio)

    # Reset buffer state
    buffer.chunks = []
    buffer.is_speech_active = False
    buffer.last_speech_time = 0.0
    buffer.silence_start_time = 0.0
    vad_service.reset_states()

    # Process with existing logic (transcribe + agent)
    try:
        # Check if session is already complete
        session_state = active_sessions[session_id]
        if session_state.get("is_complete", False):
            print(f"[VAD] Session {session_id} is already complete, ignoring audio")
            return

        # Get speaking speed from session config
        speaking_speed = "normal"
        if session_state.get("ai_voice_config"):
            speaking_speed = session_state["ai_voice_config"].speakingSpeed

        print(f"[VAD] Sending {len(full_audio)} bytes to Whisper for transcription")
        student_text = await speech_service.speech_to_text(full_audio)
        print(f"[VAD] Whisper returned: '{student_text}'")

        if not student_text or not student_text.strip():
            print(f"[VAD] Empty transcript, skipping")
            return

        # Send transcript to client
        await websocket.send_json({
            "type": "transcript",
            "content": student_text,
            "metadata": {"role": "user"}
        })

        # Process with appropriate agent
        state = active_sessions[session_id]

        if state.get("lesson_mode"):
            # Use lesson-driven agent
            print(f"[AGENT] Using LessonDrivenVoiceAgent for processing")
            lesson_state = state["lesson_state"]
            lesson_state["student_response"] = student_text

            # Process through lesson response graph (not init graph)
            lesson_state = await lesson_agent.response_graph.ainvoke(lesson_state)

            # Update main state
            state["lesson_state"] = lesson_state
            state["agent_message"] = lesson_state["agent_message"]
            state["current_question_index"] = lesson_state["current_question_index"]
            state["score"] = int(lesson_state["current_score"])
            state["is_complete"] = lesson_state["is_complete"]
            state["messages"] = lesson_state["messages"]
        else:
            # Use original agent
            print(f"[AGENT] Using original VoiceAgent for processing")
            state = await agent.process_response(state, student_text)

        active_sessions[session_id] = state

        # Send agent response
        agent_message = state["agent_message"]

        print(f"[AGENT] Sending response to client: '{agent_message}'")

        # Check if message contains both correction and next question (separated by \n\nQuestion)
        if "\n\nQuestion" in agent_message:
            # Split into correction and next question
            parts = agent_message.split("\n\n", 1)
            correction_part = parts[0]
            question_part = parts[1] if len(parts) > 1 else ""

            print(f"[AGENT] Sending correction first, then question")

            # Send correction text
            await websocket.send_json({
                "type": "text", "content": correction_part,
                "metadata": {"role": "assistant"}
            })

            # Send correction audio
            correction_audio = await speech_service.text_to_speech(correction_part, speaking_speed=speaking_speed)
            await websocket.send_json({
                "type": "audio",
                "content": base64.b64encode(correction_audio).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })

            # Send question text
            await websocket.send_json({
                "type": "text", "content": question_part,
                "metadata": {"role": "assistant"}
            })

            # Send question audio
            question_audio = await speech_service.text_to_speech(question_part, speaking_speed=speaking_speed)
            await websocket.send_json({
                "type": "audio",
                "content": base64.b64encode(question_audio).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })
        else:
            # Send as single message
            await websocket.send_json({
                "type": "text", "content": agent_message,
                "metadata": {"role": "assistant"}
            })

            word_timings = await speech_service.get_word_timings(agent_message)
            await websocket.send_json({
                "type": "word_timings", "content": json.dumps(word_timings)
            })

            audio_bytes = await speech_service.text_to_speech(agent_message, speaking_speed=speaking_speed)
            await websocket.send_json({
                "type": "audio",
                "content": base64.b64encode(audio_bytes).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })

        current_question = await agent.get_current_question(state)
        if current_question:
            await websocket.send_json({
                "type": "question",
                "content": current_question.text,
                "metadata": {
                    "id": current_question.id,
                    "topic": current_question.topic,
                    "difficulty": current_question.difficulty
                }
            })

        if state.get("is_complete", False):
            await websocket.send_json({
                "type": "status",
                "content": "complete",
                "metadata": {"score": state["score"], "total": len(state["questions"])}
            })

    except Exception as e:
        import traceback
        print(f"[VAD] Error processing utterance: {e}")
        print(f"[VAD] Traceback: {traceback.format_exc()}")
        await websocket.send_json({"type": "error", "content": str(e)})


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "AI Voice Agent API",
        "version": "1.0.0",
        "environment": settings.environment
    }


@app.get("/health")
async def health_check():
    """Detailed health check for load balancers"""
    return {
        "status": "healthy",
        "service": "AI Voice Agent API",
        "version": "1.0.0"
    }


@app.post("/api/voice/start-session")
async def start_session(request: SessionStart) -> SessionState:
    """ Start a new voice agent session """
    try:
        # Initialize config objects
        exercise_config = None
        ai_voice_config = None
        scoring_criteria = None
        
        # Priority: exercise_data > template_name > questions
        if request.exercise_data:
            print(f"[SESSION] Using exercise_data for session")
            print(f"[SESSION] Exercise ID: {request.exercise_data.get('id')}")
            print(f"[SESSION] Exercise prompt: {request.exercise_data.get('prompt')}")
            print(f"[SESSION] Questions count: {len(request.exercise_data.get('questions', []))}")

            # Parse AI voice config
            ai_config_data = request.exercise_data.get('aiVoiceConfig', {})
            ai_voice_config = AIVoiceConfig(
                personality=ai_config_data.get('personality', 'friendly_teacher'),
                speakingSpeed=ai_config_data.get('speakingSpeed', 'normal'),
                voice_id=ai_config_data.get('voice_id')
            )
            print(f"[SESSION] AI Voice Config: personality={ai_voice_config.personality}, speed={ai_voice_config.speakingSpeed}")

            # Parse scoring criteria
            scoring_data = request.exercise_data.get('scoringCriteria', {})
            scoring_criteria = ScoringCriteria(
                grammar=scoring_data.get('grammar', 0.4),
                pronunciation=scoring_data.get('pronunciation', 0.3),
                fluency=scoring_data.get('fluency', 0.3)
            )

            # Parse AI instructions with all node-breakdown.md fields
            ai_instructions_data = request.exercise_data.get('ai_instructions', {})
            ai_instructions = AIInstructions(
                task=ai_instructions_data.get('task', 'Conduct a speaking exercise conversation'),
                objective=ai_instructions_data.get('objective'),
                conversation_prompt=ai_instructions_data.get('conversation_prompt'),
                personality=ai_instructions_data.get('personality', 'friendly_teacher'),
                speaking_speed=ai_instructions_data.get('speaking_speed', 'normal'),
                instructions=ai_instructions_data.get('instructions', []),

                # Node-specific fields
                greeting=ai_instructions_data.get('greeting'),
                presentation=ai_instructions_data.get('presentation'),
                question_specific_instructions=ai_instructions_data.get('question_specific_instructions', []),
                process_user_answer_instructions=ai_instructions_data.get('process_user_answer_instructions', [])
            )
            if ai_instructions.instructions:
                print(f"[SESSION] AI Instructions: {len(ai_instructions.instructions)} custom instructions")

            # Parse full exercise config
            exercise_config = ExerciseConfig(
                id=request.exercise_data.get('id'),
                prompt=request.exercise_data.get('prompt'),
                lesson_aim=request.exercise_data.get('lesson_aim'),
                target_language=request.exercise_data.get('target_language', 'english'),
                user_language=request.exercise_data.get('user_language', 'french'),
                level=request.exercise_data.get('level', 'a1'),
                category=request.exercise_data.get('category'),
                templateName=request.exercise_data.get('templateName'),
                aiVoiceConfig=ai_voice_config,
                scoringCriteria=scoring_criteria,
                aiInstructions=ai_instructions
            )

            # Convert exercise_data questions to backend Question format
            exercise_questions = request.exercise_data.get('questions', [])
            questions = []
            print(f"[SESSION] Raw exercise questions data: {exercise_questions}")

            # Map level to difficulty
            level_to_difficulty = {
                'a1': 'easy', 'a2': 'easy',
                'b1': 'medium', 'b2': 'medium',
                'c1': 'hard', 'c2': 'hard'
            }
            difficulty = level_to_difficulty.get(exercise_config.level.lower(), 'medium')

            for i, q in enumerate(exercise_questions):
                print(f"[SESSION] Processing question {i+1}: {q}")
                # Convert frontend exercise question format to backend Question format
                expected_topics = q.get('expectedTopics', [])
                topic = expected_topics[0] if expected_topics and len(expected_topics) > 0 else 'general'

                question = Question(
                    id=q.get('id', i+1),
                    text=q.get('text', ''),
                    expected_answer=q.get('expected_answer', ''),
                    topic=topic,
                    difficulty=difficulty,
                    translation=q.get('translation'),
                    hints=q.get('hints', []),
                    expectedTopics=expected_topics
                )
                questions.append(question)
                print(f"[SESSION] Converted question: id={question.id}, text='{question.text}', topic='{question.topic}', hints={question.hints}")

            # Use exercise data for custom greeting and context
            exercise_prompt = request.exercise_data.get('prompt', 'the topic')
            custom_greeting = f"Hello! Let's practice speaking English. {exercise_prompt}. I'll ask you some questions."
            custom_closing = "Great job completing this speaking exercise! You did well!"
            template_name = f"Exercise: {request.exercise_data.get('lesson_aim', 'Speaking Practice')}"

            print(f"[SESSION] Successfully converted {len(questions)} questions for voice agent")
            print(f"[SESSION] Custom greeting: {custom_greeting}")
            print(f"[SESSION] Questions list: {[q.text for q in questions]}")

        elif request.template_name:
            print(f"[SESSION] Using template_name: {request.template_name}")
            templates = load_conversation_templates()
            if request.template_name not in templates:
                raise_template_not_found(request.template_name)
            template = templates[request.template_name]
            questions = template_to_questions(template)
            custom_greeting = template.greeting
            custom_closing = template.closing
            template_name = request.template_name
        elif request.questions:
            print(f"[SESSION] Using direct questions: {len(request.questions)} questions")
            questions = request.questions
            custom_greeting, custom_closing, template_name = None, None, None
        else:
            raise_missing_exercise_data()

        # Use lesson-driven agent for exercise_data, original agent for templates/questions
        if request.exercise_data:
            print(f"[SESSION] Using LessonDrivenVoiceAgent for strict JSON configuration")

            # Create lesson conversation state for new agent
            session_id = str(uuid.uuid4())
            # Convert Pydantic model to dict for LangGraph state compatibility
            lesson_config_dict = exercise_config.model_dump() if exercise_config else None
            print(f"[SESSION] Serialized lesson_config: {lesson_config_dict is not None}")

            lesson_state = {
                "session_id": session_id,
                "student_id": request.student_id,
                "lesson_config": lesson_config_dict,
                "questions": questions,
                "current_question_index": 0,
                "student_response": "",
                "response_category": None,
                "current_score": 0.0,
                "question_scores": [],
                "misunderstanding_count": 0,
                "consecutive_misunderstandings": 0,
                "asked_french_translation": False,
                "repeat_attempts_current_question": 0,
                "extension_question_asked": False,
                "extension_question": None,
                "agent_message": "",
                "should_continue": True,
                "is_complete": False,
                "messages": []
            }

            # Process through lesson agent initialization with better error handling
            try:
                print(f"[SESSION] Invoking lesson agent with state keys: {list(lesson_state.keys())}")
                lesson_state = await lesson_agent.graph.ainvoke(lesson_state)
                print(f"[SESSION] ✅ Lesson agent initialization successful")
            except Exception as lesson_error:
                print(f"[SESSION] ❌ Lesson agent failed: {lesson_error}")
                print(f"[SESSION] Error type: {type(lesson_error).__name__}")
                import traceback
                print(f"[SESSION] Traceback: {traceback.format_exc()}")
                # Re-raise with detailed context using structured error handling
                context = {
                    "agent_type": "LessonDrivenVoiceAgent",
                    "exercise_id": exercise_config.id if exercise_config else None,
                    "lesson_config_keys": list(lesson_config_dict.keys()) if lesson_config_dict else [],
                    "questions_count": len(questions)
                }
                raise_agent_initialization_error(lesson_error, context)

            # Convert to compatible format for existing system
            state = {
                "session_id": lesson_state["session_id"],
                "student_id": lesson_state["student_id"],
                "questions": lesson_state["questions"],
                "current_question_index": lesson_state["current_question_index"],
                "score": int(lesson_state["current_score"]),
                "messages": lesson_state["messages"],
                "is_complete": lesson_state["is_complete"],
                "ai_voice_config": ai_voice_config,
                "agent_message": lesson_state["agent_message"],
                "lesson_mode": True,  # Flag to use lesson agent for processing
                "lesson_state": lesson_state  # Store full lesson state
            }
        else:
            print(f"[SESSION] Using original VoiceAgent for template/questions mode")
            state = await agent.start_session(
                student_id=request.student_id,
                questions=questions,
                custom_greeting=custom_greeting,
                custom_closing=custom_closing,
                template_name=template_name,
                exercise_config=exercise_config,
                ai_voice_config=ai_voice_config,
                scoring_criteria=scoring_criteria
            )
        active_sessions[state["session_id"]] = state

        # Convert conversation history for response
        conversation_history = [
            {"role": getattr(msg, 'type', 'assistant'), "content": msg.content}
            if hasattr(msg, 'content') else msg
            for msg in state["messages"]
        ]

        return SessionState(
            session_id=state["session_id"], student_id=state["student_id"],
            questions=state["questions"], current_question_index=state["current_question_index"],
            score=state["score"], conversation_history=conversation_history,
            is_active=not state["is_complete"]
        )
    except VoiceAPIException:
        # Re-raise VoiceAPIExceptions so they get handled by our global exception handler
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/api/voice/stream/{session_id}")
async def voice_stream(
    websocket: WebSocket,
    session_id: str,
    api_key: Optional[str] = Query(None, alias="api_key")
):
    """ WebSocket endpoint for real-time voice interaction with VAD """
    # Validate API key for WebSocket connections
    if not await validate_api_key_websocket(api_key):
        await websocket.close(code=4001, reason="Invalid or missing API key")
        return

    await websocket.accept()
    print(f"--- WebSocket connected for session {session_id} ---")

    if session_id not in active_sessions:
        # Send structured error to WebSocket client
        try:
            from models.error_models import COMMON_ERRORS
            error = COMMON_ERRORS["session_not_found"].copy()
            error.context = {"session_id": session_id}
            await websocket.send_json({
                "type": "error",
                "content": error.message,
                "details": error.dict()
            })
        except:
            await websocket.send_json({"type": "error", "content": "Session not found"})
        await websocket.close()
        return

    # Initialize buffer for this session
    active_audio_buffers[session_id] = AudioBuffer()
    
    try:
        # Get speaking speed from session config
        session_state = active_sessions[session_id]
        speaking_speed = "normal"
        if session_state.get("ai_voice_config"):
            speaking_speed = session_state["ai_voice_config"].speakingSpeed
        print(f"--- Using speaking speed: {speaking_speed} for session {session_id} ---")
        
        # Send initial greeting from the session state
        initial_message = session_state.get("agent_message")
        if initial_message:
            print(f"--- Sending initial greeting for {session_id} ---")
            await websocket.send_json({"type": "text", "content": initial_message, "metadata": {"role": "assistant"}})
            word_timings = await speech_service.get_word_timings(initial_message)
            await websocket.send_json({"type": "word_timings", "content": json.dumps(word_timings)})
            audio_bytes = await speech_service.text_to_speech(initial_message, speaking_speed=speaking_speed)
            await websocket.send_json({
                "type": "audio", "content": base64.b64encode(audio_bytes).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })
            print(f"--- Initial greeting sent for {session_id} ---")


        # Main conversation loop
        while True:
            message = await websocket.receive_json()
            msg_type = message.get("type")
            
            if msg_type == "audio":
                content = message.get("content")
                audio_data = base64.b64decode(content)

                # Process with VAD (no more timers!)
                await process_audio_chunk(session_id, audio_data, websocket)

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong", "content": "ok"})

    except WebSocketDisconnect:
        print(f"--- WebSocket disconnected for session {session_id} ---")
    except Exception as e:
        print(f"❌❌❌ Error in WebSocket for {session_id}: {e} ❌❌❌")
        try:
            await websocket.send_json({"type": "error", "content": str(e)})
        except Exception:
            pass # Ignore if we can't even send an error
    finally:
        # Cleanup session resources
        print(f"--- Cleaning up resources for session {session_id} ---")
        if session_id in active_audio_buffers:
            del active_audio_buffers[session_id]
        vad_service.reset_states()
        if session_id in active_sessions:
            # You might want to decide if the session itself should be deleted
            # For now, we'll keep it for potential reconnection/review
            pass
        print(f"--- Cleanup complete for session {session_id} ---")

# Other endpoints are duplicated and can be removed for clarity, but left for now
# as the focus is on the voice_stream endpoint.

# ... (rest of the file is assumed to be correct)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=not settings.is_production,  # Only reload in development
        log_level="info" if settings.debug else "warning",
        workers=1,  # WebSocket requires single worker (or use sticky sessions)
    )


