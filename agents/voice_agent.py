from typing import TypedDict, Annotated, Literal, Optional
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from models.schemas import Question, GrammarValidation, StorageRequest, ExerciseConfig, AIVoiceConfig, ScoringCriteria
from services.grammar_service import GrammarService
from services.speech_service import SpeechService
from services.storage_service import StorageService
import uuid


class ConversationState(TypedDict):
    """State of the conversation maintained by LangGraph"""
    session_id: str
    student_id: str
    questions: list[Question]
    current_question_index: int
    score: int
    grammar_scores: list[float]  # Individual grammar scores per question
    student_response: str
    validation_result: GrammarValidation | None
    agent_message: str
    should_repeat_question: bool
    is_complete: bool
    messages: Annotated[list, add_messages]
    # Template-specific fields
    custom_greeting: str | None
    custom_closing: str | None
    conversation_template: str | None
    # Full exercise configuration
    exercise_config: ExerciseConfig | None
    ai_voice_config: AIVoiceConfig | None
    scoring_criteria: ScoringCriteria | None


class VoiceAgent:
    """
    LangGraph-based voice agent for English learning

    Conversation flow:
    START → GREET → ASK_QUESTION → LISTEN → VALIDATE →
    (if correct) → PRAISE → NEXT_QUESTION
    (if incorrect) → CORRECT → REPEAT_QUESTION
    """

    def __init__(self, grammar_service=None, speech_service=None, storage_service=None):
        # Use provided services or initialize default ones
        print(f"🤖 VoiceAgent init: grammar_service={grammar_service is not None}, speech_service={speech_service is not None}, storage_service={storage_service is not None}")

        if grammar_service is not None:
            self.grammar_service = grammar_service
            print("✓ Using provided GrammarService")
        else:
            print("⚠ Creating default GrammarService")
            self.grammar_service = GrammarService()

        self.speech_service = speech_service or SpeechService()
        self.storage_service = storage_service or StorageService()
        self.init_graph = self._build_init_graph()
        self.response_graph = self._build_response_graph()

    def _build_init_graph(self) -> StateGraph:
        """Build graph for initializing session - just greeting and first question"""
        workflow = StateGraph(ConversationState)

        workflow.add_node("greet", self._greet_student)
        workflow.add_node("ask_question", self._ask_question)

        workflow.set_entry_point("greet")
        workflow.add_edge("greet", "ask_question")
        workflow.add_edge("ask_question", END)

        return workflow.compile()

    def _route_after_response(self, state: ConversationState) -> Literal["continue", "end"]:
        """Route after praise or correction - check if session is complete"""
        if state["current_question_index"] >= len(state["questions"]):
            return "end"
        return "continue"

    def _build_response_graph(self) -> StateGraph:
        """Build graph for processing student responses"""
        workflow = StateGraph(ConversationState)

        # Add nodes for response processing
        workflow.add_node("validate_response", self._validate_response)
        workflow.add_node("ask_question", self._ask_question)
        workflow.add_node("praise_correct", self._praise_correct)
        workflow.add_node("correct_answer", self._correct_answer)
        workflow.add_node("conclude", self._conclude_session)

        # Start from validation
        workflow.set_entry_point("validate_response")

        # Conditional routing based on validation
        workflow.add_conditional_edges(
            "validate_response",
            self._route_after_validation,
            {
                "praise": "praise_correct",
                "correct": "correct_answer",
                "repeat": "ask_question"
            }
        )

        # If repeating, go back to asking and stop
        workflow.add_edge("ask_question", END)

        # After praise, either conclude or end
        workflow.add_conditional_edges(
            "praise_correct",
            self._route_after_response,
            {
                "continue": END,
                "end": "conclude"
            }
        )

        # IMPORTANT: Stop after correction so the message gets sent
        # Then on next response, we'll ask the next question
        workflow.add_conditional_edges(
            "correct_answer",
            self._route_after_response,
            {
                "continue": END,
                "end": "conclude"
            }
        )

        workflow.add_edge("conclude", END)

        return workflow.compile()

    async def _greet_student(self, state: ConversationState) -> ConversationState:
        """Greet the student and explain the objective"""
        # Use custom greeting from template if available
        if state.get("custom_greeting"):
            greeting = state["custom_greeting"]
        else:
            greeting = (
                "Hello! Welcome to your English practice session. "
                "Today we'll work on improving your grammar skills. "
                f"I have {len(state['questions'])} questions for you. "
                "For each question, please answer in a complete sentence. "
                "I'll provide feedback and help you improve. "
                "Let's get started!"
            )

        state["agent_message"] = greeting
        state["messages"].append({"role": "assistant", "content": greeting})
        return state

    async def _ask_question(self, state: ConversationState) -> ConversationState:
        """Ask the current question"""
        idx = state["current_question_index"]

        if idx >= len(state["questions"]):
            state["is_complete"] = True
            return state

        question = state["questions"][idx]

        if state.get("should_repeat_question", False):
            message = f"Let me repeat the question: {question.text}"
            state["should_repeat_question"] = False
        else:
            message = f"Question {idx + 1}: {question.text}"

        state["agent_message"] = message
        state["messages"].append({"role": "assistant", "content": message})
        return state

    async def _validate_response(self, state: ConversationState) -> ConversationState:
        """Validate the student's response"""
        idx = state["current_question_index"]

        # Check if we're past the end of questions (session complete)
        if idx >= len(state["questions"]):
            print(f"[VALIDATION] Ignoring response - session is complete (question {idx + 1} of {len(state['questions'])})")
            state["is_complete"] = True
            state["validation_result"] = None
            return state

        question = state["questions"][idx]
        student_answer = state["student_response"]

        # Check for repeat request
        if "repeat" in student_answer.lower() or "again" in student_answer.lower():
            state["should_repeat_question"] = True
            state["validation_result"] = None
            return state

        # Validate response by directly comparing with expected answer for fill-in-the-blank
        normalized_student_answer = student_answer.lower().strip()
        normalized_expected_answer = question.expected_answer.lower().strip()

        print(f"[VALIDATION] Student: '{normalized_student_answer}' | Expected: '{normalized_expected_answer}'")

        # Strict validation: only accept exact match
        # Remove overly lenient "contains" check that was marking wrong answers as correct
        is_correct = normalized_student_answer == normalized_expected_answer

        print(f"[VALIDATION] Result: {'CORRECT' if is_correct else 'INCORRECT'}")

        validation = GrammarValidation(
            is_correct=is_correct,
            corrections=[],  # No detailed corrections for simple fill-in-the-blank comparison
            feedback="Great job!" if is_correct else f"The correct answer is: {question.expected_answer}",
            student_answer=student_answer,
            expected_answer=question.expected_answer
        )

        state["validation_result"] = validation

        # Store the interaction
        storage_request = StorageRequest(
            session_id=state["session_id"],
            student_id=state["student_id"],
            question_id=question.id,
            question_text=question.text,
            student_answer=student_answer,
            is_correct=validation.is_correct,
            corrections=validation.corrections
        )

        # Save asynchronously (don't wait for completion)
        await self.storage_service.save_interaction_local(storage_request)

        return state

    async def _praise_correct(self, state: ConversationState) -> ConversationState:
        """Provide praise for correct answer"""
        idx = state["current_question_index"]
        question = state["questions"][idx]

        praise = await self.grammar_service.generate_praise(question.difficulty)
        praise_message = f"{praise} That's correct!"

        # Increment score
        state["score"] += 1

        # Move to next question
        state["current_question_index"] += 1

        # If there are more questions, append the next question to the praise
        if state["current_question_index"] < len(state["questions"]):
            next_question = state["questions"][state["current_question_index"]]
            full_message = f"{praise_message}\n\nQuestion {state['current_question_index'] + 1}: {next_question.text}"
        else:
            full_message = praise_message

        state["agent_message"] = full_message
        state["messages"].append({"role": "assistant", "content": full_message})
        state["student_response"] = ""
        state["validation_result"] = None

        return state

    async def _correct_answer(self, state: ConversationState) -> ConversationState:
        """Provide correction for incorrect answer using implicit correction style"""
        idx = state["current_question_index"]
        question = state["questions"][idx]
        student_answer = state["student_response"]

        print(f"[GRAMMAR] Calling GrammarService to analyze: '{student_answer}'")

        # Extract config values
        exercise_config = state.get("exercise_config")
        ai_voice_config = state.get("ai_voice_config")
        
        personality = "friendly_teacher"
        level = "a1"
        lesson_aim = None
        user_language = "french"
        custom_instructions = []
        
        if ai_voice_config:
            personality = ai_voice_config.personality
        if exercise_config:
            level = exercise_config.level
            lesson_aim = exercise_config.lesson_aim
            user_language = exercise_config.user_language
            # Get custom instructions if available
            if exercise_config.aiInstructions and exercise_config.aiInstructions.instructions:
                custom_instructions = exercise_config.aiInstructions.instructions

        # Use GrammarService to analyze the student's answer with LLM
        grammar_validation = await self.grammar_service.validate_answer(
            question=question.text,
            student_answer=student_answer,
            expected_answer=question.expected_answer,
            personality=personality,
            level=level,
            lesson_aim=lesson_aim,
            hints=question.hints if question.hints else None,
            user_language=user_language,
            custom_instructions=custom_instructions
        )

        # Track grammar score
        state["grammar_scores"].append(grammar_validation.grammar_score)

        print(f"[GRAMMAR] GrammarService result: is_correct={grammar_validation.is_correct}, is_too_confused={grammar_validation.is_too_confused}, score={grammar_validation.grammar_score}")

        # Format the correction message (implicit style or ask to repeat if too confused)
        correction = await self.grammar_service.format_correction(grammar_validation)

        # If too confused, don't move to next question - stay on current and ask to repeat
        if grammar_validation.is_too_confused:
            state["agent_message"] = correction
            state["messages"].append({"role": "assistant", "content": correction})
            state["student_response"] = ""
            state["validation_result"] = None
            # Don't increment question index - stay on same question
            return state

        # Move to next question (only if not too confused)
        state["current_question_index"] += 1

        # If there are more questions, append the next question to the correction
        if state["current_question_index"] < len(state["questions"]):
            next_question = state["questions"][state["current_question_index"]]
            full_message = f"{correction}\n\nQuestion {state['current_question_index'] + 1}: {next_question.text}"
        else:
            full_message = correction

        state["agent_message"] = full_message
        state["messages"].append({"role": "assistant", "content": full_message})
        state["student_response"] = ""
        state["validation_result"] = None

        return state

    async def _next_question(self, state: ConversationState) -> ConversationState:
        """Move to next question"""
        state["current_question_index"] += 1
        state["student_response"] = ""
        state["validation_result"] = None

        return state

    async def _conclude_session(self, state: ConversationState) -> ConversationState:
        """Conclude the session with final score using weighted scoring criteria"""
        # Use custom closing from template if available
        if state.get("custom_closing"):
            conclusion = state["custom_closing"]
        else:
            total = len(state["questions"])
            correct_count = state["score"]
            
            # Calculate weighted score if scoring criteria is available
            scoring_criteria = state.get("scoring_criteria")
            grammar_scores = state.get("grammar_scores", [])
            
            if scoring_criteria and grammar_scores:
                # Calculate average grammar score
                avg_grammar = sum(grammar_scores) / len(grammar_scores) if grammar_scores else 0
                
                # Apply weights (pronunciation and fluency not yet implemented, use grammar as proxy)
                weighted_score = (
                    avg_grammar * scoring_criteria.grammar +
                    avg_grammar * scoring_criteria.pronunciation +  # TODO: implement pronunciation scoring
                    avg_grammar * scoring_criteria.fluency  # TODO: implement fluency scoring
                )
                percentage = weighted_score * 100
                
                conclusion = (
                    f"Great job! You've completed the session. "
                    f"You answered {correct_count} out of {total} questions correctly. "
                    f"Your weighted score is {percentage:.0f}%! "
                )
            else:
                # Fallback to simple percentage
                percentage = (correct_count / total * 100) if total > 0 else 0
                conclusion = (
                    f"Great job! You've completed the session. "
                    f"Your final score is {correct_count} out of {total}, "
                    f"that's {percentage:.0f}%! "
                )

            if percentage >= 80:
                conclusion += "Excellent work! Keep practicing!"
            elif percentage >= 60:
                conclusion += "Good effort! Keep improving!"
            else:
                conclusion += "Keep practicing, you're getting better!"

        state["agent_message"] = conclusion
        state["messages"].append({"role": "assistant", "content": conclusion})
        state["is_complete"] = True

        return state

    def _route_after_validation(self, state: ConversationState) -> Literal["praise", "correct", "repeat"]:
        """Route after validation based on result"""
        # If validation_result is None, it means we should repeat or session is complete
        if state.get("validation_result") is None:
            if state.get("should_repeat_question", False):
                return "repeat"
            # If no validation result and not repeating, must be out of bounds - just repeat
            # (This is a safety fallback)
            return "repeat"

        if state["validation_result"].is_correct:
            return "praise"
        else:
            return "correct"

    def _route_after_next(self, state: ConversationState) -> Literal["continue", "end"]:
        """Route after moving to next question (DEPRECATED - kept for compatibility)"""
        if state["current_question_index"] >= len(state["questions"]):
            return "end"
        return "continue"

    async def start_session(
        self,
        student_id: str,
        questions: list[Question],
        custom_greeting: str = None,
        custom_closing: str = None,
        template_name: str = None,
        exercise_config: ExerciseConfig = None,
        ai_voice_config: AIVoiceConfig = None,
        scoring_criteria: ScoringCriteria = None
    ) -> ConversationState:
        """
        Start a new conversation session

        Args:
            student_id: Unique identifier for the student
            questions: List of questions for the session
            custom_greeting: Optional custom greeting from template
            custom_closing: Optional custom closing from template
            template_name: Optional template name for reference
            exercise_config: Full exercise configuration from JSON
            ai_voice_config: AI voice settings (personality, speed)
            scoring_criteria: Scoring weights for evaluation

        Returns initial state after greeting
        """
        initial_state: ConversationState = {
            "session_id": str(uuid.uuid4()),
            "student_id": student_id,
            "questions": questions,
            "current_question_index": 0,
            "score": 0,
            "grammar_scores": [],
            "student_response": "",
            "validation_result": None,
            "agent_message": "",
            "should_repeat_question": False,
            "is_complete": False,
            "messages": [],
            "custom_greeting": custom_greeting,
            "custom_closing": custom_closing,
            "conversation_template": template_name,
            "exercise_config": exercise_config,
            "ai_voice_config": ai_voice_config,
            "scoring_criteria": scoring_criteria
        }

        # Run init graph: greet -> ask_question, then stop
        result = await self.init_graph.ainvoke(initial_state)
        return result

    async def process_response(self, state: ConversationState, student_response: str) -> ConversationState:
        """
        Process student's response and continue conversation

        Updates state with student response and runs next steps
        """
        state["student_response"] = student_response
        state["messages"].append({"role": "user", "content": student_response})

        # Use response graph: validate -> praise/correct -> next_question -> ask_question
        result = await self.response_graph.ainvoke(state)
        return result

    async def get_current_question(self, state: ConversationState) -> Question | None:
        """Get the current question from state"""
        idx = state["current_question_index"]
        if idx < len(state["questions"]):
            return state["questions"][idx]
        return None
