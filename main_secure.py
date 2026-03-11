from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import json
import asyncio
import base64
from typing import Dict, List, Optional

# Use secure configuration
from config_secure import get_secure_settings
from middleware.auth import APIKeyMiddleware, validate_api_key_websocket

# Load secure settings
settings = get_secure_settings()

from models.schemas import (
    SessionStart,
    VoiceMessage,
    Question,
    SessionState
)
from agents.voice_agent import VoiceAgent, ConversationState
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

# --- VAD Configuration (from secure settings) ---
MIN_SILENCE_DURATION = settings.min_silence_duration
MAX_SILENCE_DURATION = settings.max_silence_duration
MIN_SPEECH_DURATION = settings.min_speech_duration
# --- End VAD Configuration ---

# Initialize services with secure settings
speech_service = SpeechService(
    elevenlabs_api_key=settings.elevenlabs_api_key,
    openai_api_key=settings.openai_api_key,
    voice_id=settings.elevenlabs_voice_id
)

storage_service = StorageService(
    api_url=settings.storage_api_url,
    api_key=settings.storage_api_key
)

from services.grammar_service import GrammarService
print(f"🔧 OpenAI API key value: {repr(settings.openai_api_key)}")
print(f"🔧 Initializing GrammarService with API key: {settings.openai_api_key[:10] if settings.openai_api_key else 'None'}...")
grammar_service = GrammarService(openai_api_key=settings.openai_api_key)
print(f"✓ GrammarService initialized successfully")

vad_service = VADService(threshold=0.3)  # Lower threshold for better sensitivity

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    print(f"🚀 Starting LingoFlow Voice API in {settings.environment} mode")
    print(f"🔒 Secrets validation: {'✓ PASSED' if settings.api_key else '✗ FAILED'}")
    yield
    print("🛑 Shutting down LingoFlow Voice API")

app = FastAPI(
    title="AI Voice Agent API",
    description="FastAPI backend for English learning voice agent with secure Docker secrets",
    version="1.0.0",
    lifespan=lifespan
)

# Add API Key middleware (it reads settings internally)
app.add_middleware(APIKeyMiddleware)

# CORS configuration from secure settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    """Root endpoint with service information"""
    return {
        "status": "ok",
        "service": "AI Voice Agent API",
        "version": "1.0.0",
        "environment": settings.environment
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "AI Voice Agent API",
        "version": "1.0.0"
    }

@app.post("/api/voice/start-session", response_model=SessionState)
async def start_voice_session(session_request: SessionStart):
    """Start a new voice learning session"""
    try:
        # Create voice agent with secure services
        agent = VoiceAgent(
            grammar_service=grammar_service,
            speech_service=speech_service,
            storage_service=storage_service
        )

        # Handle template vs direct questions
        if session_request.template_name:
            from utils.question_parser import load_conversation_templates, template_to_questions
            templates = load_conversation_templates()
            if session_request.template_name not in templates:
                raise HTTPException(status_code=404, detail="Template not found")
            template = templates[session_request.template_name]
            questions = template_to_questions(template)
            custom_greeting = template.greeting
            custom_closing = getattr(template, 'closing', None)
            template_name = session_request.template_name
        else:
            # Use provided questions or create default ones for testing
            questions = session_request.questions or [
                Question(
                    id=1,
                    text="How are you today?",
                    expected_answer="I am fine, thank you.",
                    topic="greetings",
                    difficulty="easy"
                )
            ]
            custom_greeting = None
            custom_closing = None
            template_name = None

        # Initialize conversation with session parameters
        conversation_state = await agent.start_session(
            student_id=session_request.student_id or "test_student",
            questions=questions,
            custom_greeting=custom_greeting,
            custom_closing=custom_closing,
            template_name=template_name
        )

        # Store session (conversation_state is AddableValuesDict from LangGraph)
        session_id = conversation_state["session_id"]
        active_sessions[session_id] = conversation_state
        active_audio_buffers[session_id] = AudioBuffer()

        # Save to storage if configured (skip if method doesn't exist)
        if settings.storage_api_key and hasattr(storage_service, 'save_session'):
            await storage_service.save_session(conversation_state)

        return conversation_state

    except Exception as e:
        import traceback
        print(f"❌ DETAILED ERROR: {str(e)}")
        print(f"❌ TRACEBACK: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Failed to start session: {str(e)}")

# --- VAD Helper Functions ---
async def process_audio_chunk(
    session_id: str,
    audio_chunk: bytes,
    websocket: WebSocket
):
    """
    Process incoming audio chunk with Silero VAD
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
        if not buffer.is_speech_active:
            print(f"[VAD] Speech started for {session_id}")
            buffer.is_speech_active = True
            buffer.buffer_start_time = current_time
            buffer.chunks = []

        buffer.last_speech_time = current_time
        buffer.silence_start_time = 0.0
        buffer.chunks.append(audio_chunk)

    else:
        if buffer.is_speech_active:
            if buffer.silence_start_time == 0.0:
                buffer.silence_start_time = current_time
                buffer.chunks.append(audio_chunk)
            else:
                silence_duration = current_time - buffer.silence_start_time

                if silence_duration < MIN_SILENCE_DURATION:
                    buffer.chunks.append(audio_chunk)
                elif MIN_SILENCE_DURATION <= silence_duration <= MAX_SILENCE_DURATION:
                    print(f"[VAD] Finalizing utterance for {session_id} after {silence_duration:.2f}s silence")
                    await finalize_utterance(session_id, websocket)
                else:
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

    import time
    speech_duration = time.time() - buffer.buffer_start_time
    if speech_duration < MIN_SPEECH_DURATION:
        print(f"[VAD] Speech too short ({speech_duration:.2f}s), ignoring")
        buffer.chunks = []
        buffer.is_speech_active = False
        vad_service.reset_states()
        return

    print(f"[VAD] Processing {len(buffer.chunks)} chunks for {session_id}")

    # Combine WAV chunks properly
    if len(buffer.chunks) == 1:
        full_audio = buffer.chunks[0]
    else:
        full_audio = bytearray(buffer.chunks[0])
        for chunk in buffer.chunks[1:]:
            if len(chunk) > 44:
                full_audio.extend(chunk[44:])

        import struct
        data_size = len(full_audio) - 44
        file_size = len(full_audio) - 8
        struct.pack_into('<I', full_audio, 4, file_size)
        struct.pack_into('<I', full_audio, 40, data_size)
        full_audio = bytes(full_audio)

    buffer.chunks = []
    buffer.is_speech_active = False
    buffer.last_speech_time = 0.0
    buffer.silence_start_time = 0.0
    vad_service.reset_states()

    try:
        if active_sessions[session_id].get("is_complete", False):
            print(f"[VAD] Session {session_id} is already complete, ignoring audio")
            return

        print(f"[VAD] Sending {len(full_audio)} bytes to Whisper for transcription")
        student_text = await speech_service.speech_to_text(full_audio)
        print(f"[VAD] Whisper returned: '{student_text}'")

        if not student_text or not student_text.strip():
            print(f"[VAD] Empty transcript, skipping")
            return

        await websocket.send_json({
            "type": "transcript",
            "content": student_text,
            "metadata": {"role": "user"}
        })

        # Create agent for processing
        agent = VoiceAgent(
            grammar_service=grammar_service,
            speech_service=speech_service,
            storage_service=storage_service
        )

        state = active_sessions[session_id]
        state = await agent.process_response(state, student_text)
        active_sessions[session_id] = state

        agent_message = state["agent_message"]
        print(f"[AGENT] Sending response to client: '{agent_message}'")

        if "\n\nQuestion" in agent_message:
            parts = agent_message.split("\n\n", 1)
            correction_part = parts[0]
            question_part = parts[1] if len(parts) > 1 else ""

            await websocket.send_json({
                "type": "text", "content": correction_part,
                "metadata": {"role": "assistant"}
            })
            correction_audio = await speech_service.text_to_speech(correction_part)
            await websocket.send_json({
                "type": "audio",
                "content": base64.b64encode(correction_audio).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })
            await websocket.send_json({
                "type": "text", "content": question_part,
                "metadata": {"role": "assistant"}
            })
            question_audio = await speech_service.text_to_speech(question_part)
            await websocket.send_json({
                "type": "audio",
                "content": base64.b64encode(question_audio).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })
        else:
            await websocket.send_json({
                "type": "text", "content": agent_message,
                "metadata": {"role": "assistant"}
            })
            word_timings = await speech_service.get_word_timings(agent_message)
            await websocket.send_json({
                "type": "word_timings", "content": json.dumps(word_timings)
            })
            audio_bytes = await speech_service.text_to_speech(agent_message)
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


@app.websocket("/api/voice/stream/{session_id}")
async def voice_stream(
    websocket: WebSocket,
    session_id: str,
    api_key: Optional[str] = Query(None, alias="api_key")
):
    """WebSocket endpoint for real-time voice interaction with VAD"""
    # Validate API key for WebSocket connections
    if not await validate_api_key_websocket(api_key):
        await websocket.close(code=4001, reason="Invalid or missing API key")
        return

    await websocket.accept()
    print(f"--- WebSocket connected for session {session_id} ---")

    if session_id not in active_sessions:
        await websocket.send_json({"type": "error", "content": "Session not found"})
        await websocket.close()
        return

    active_audio_buffers[session_id] = AudioBuffer()

    try:
        initial_message = active_sessions[session_id].get("agent_message")
        if initial_message:
            print(f"--- Sending initial greeting for {session_id} ---")
            await websocket.send_json({"type": "text", "content": initial_message, "metadata": {"role": "assistant"}})
            word_timings = await speech_service.get_word_timings(initial_message)
            await websocket.send_json({"type": "word_timings", "content": json.dumps(word_timings)})
            audio_bytes = await speech_service.text_to_speech(initial_message)
            await websocket.send_json({
                "type": "audio", "content": base64.b64encode(audio_bytes).decode('utf-8'),
                "metadata": {"format": "mp3", "encoding": "base64"}
            })
            print(f"--- Initial greeting sent for {session_id} ---")

        while True:
            message = await websocket.receive_json()
            msg_type = message.get("type")

            if msg_type == "audio":
                content = message.get("content")
                audio_data = base64.b64decode(content)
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
            pass
    finally:
        print(f"--- Cleaning up resources for session {session_id} ---")
        if session_id in active_audio_buffers:
            del active_audio_buffers[session_id]
        vad_service.reset_states()
        print(f"--- Cleanup complete for session {session_id} ---")


if __name__ == "__main__":
    import uvicorn

    # Show configuration status
    print("\n" + "="*50)
    print("🔒 SECURE CONFIGURATION STATUS")
    print("="*50)

    config_status = {
        "Environment": settings.environment,
        "Host": f"{settings.host}:{settings.port}",
        "CORS Origins": len(settings.cors_origins_list),
        "ElevenLabs API Key": "✓ Loaded" if settings.elevenlabs_api_key else "✗ Missing",
        "OpenAI API Key": "✓ Loaded" if settings.openai_api_key else "✗ Missing",
        "API Key": "✓ Loaded" if settings.api_key else "✗ Missing",
        "Storage API Key": "✓ Loaded" if settings.storage_api_key else "✗ Optional"
    }

    for key, value in config_status.items():
        print(f"{key:<20}: {value}")

    print("="*50 + "\n")

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info" if settings.debug else "warning"
    )