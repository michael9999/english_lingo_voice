from typing import TypedDict, Annotated, Literal, Optional, List, Dict
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from operator import add
from models.schemas import Question, ExerciseConfig, AIVoiceConfig, ScoringCriteria, AIInstructions
from services.grammar_service import GrammarService
from services.speech_service import SpeechService
from services.storage_service import StorageService
import uuid


class LessonConversationState(TypedDict):
    """Enhanced state for lesson-driven conversation with proper LangGraph annotations"""
    # Session basics - these should not change after initialization
    session_id: str
    student_id: str
    lesson_config: dict  # Changed from ExerciseConfig to dict for serialization compatibility
    questions: List[Question]

    # Current conversation state
    current_question_index: int
    student_response: str
    response_category: Literal["misunderstanding", "partial_correct", "faultless"] | None

    # Scoring - use add reducer for accumulating scores
    current_score: Annotated[float, add]
    question_scores: Annotated[List[float], add]

    # Adaptive behavior tracking - use add reducer for counters
    misunderstanding_count: Annotated[int, add]
    consecutive_misunderstandings: int
    asked_french_translation: bool
    repeat_attempts_current_question: int

    # Extension question handling
    extension_question_asked: bool
    extension_question: str | None

    # Agent responses - these will be replaced, not accumulated
    agent_message: str
    should_continue: bool
    is_complete: bool

    # Messages use the standard add_messages reducer
    messages: Annotated[List, add_messages]


class LessonDrivenVoiceAgent:
    """
    LangGraph agent that follows your exact node breakdown structure
    All behavior driven by lesson JSON configuration
    """

    def __init__(self, grammar_service, speech_service, storage_service):
        self.grammar_service = grammar_service
        self.speech_service = speech_service
        self.storage_service = storage_service
        # Build initialization graph (just greeting and first question)
        self.graph = self._build_init_graph()
        # Build response processing graph for handling student answers
        self.response_graph = self._build_response_graph()

    def _build_init_graph(self) -> StateGraph:
        """Build initialization graph: config → greet → ask first question"""
        workflow = StateGraph(LessonConversationState)

        # Only the initialization nodes
        workflow.add_node("read_config", self._read_all_config_info)
        workflow.add_node("greet_student", self._greet_student)
        workflow.add_node("ask_question", self._ask_questions)

        # Entry point and linear flow
        workflow.set_entry_point("read_config")
        workflow.add_edge("read_config", "greet_student")
        workflow.add_edge("greet_student", "ask_question")
        workflow.add_edge("ask_question", END)

        return workflow.compile()

    def _build_response_graph(self) -> StateGraph:
        """Build response processing graph: process student answer → route → next question or end"""
        workflow = StateGraph(LessonConversationState)

        # Response processing nodes
        workflow.add_node("process_response", self._process_response)
        workflow.add_node("handle_misunderstanding", self._handle_misunderstanding)
        workflow.add_node("handle_partial_correct", self._handle_partial_correct)
        workflow.add_node("handle_faultless", self._handle_faultless)
        workflow.add_node("ask_extension_question", self._ask_extension_question)
        workflow.add_node("continue_to_next_question", self._continue_to_next_question)
        workflow.add_node("ask_question", self._ask_questions)
        workflow.add_node("end_exercise", self._end_of_exercise)
        workflow.add_node("redirect_to_theory", self._redirect_to_theory)

        # Entry: process the student response
        workflow.set_entry_point("process_response")

        # Route based on response category
        workflow.add_conditional_edges(
            "process_response",
            self._route_by_response_category,
            {
                "misunderstanding": "handle_misunderstanding",
                "partial_correct": "handle_partial_correct",
                "faultless": "handle_faultless"
            }
        )

        # Misunderstanding flow
        workflow.add_conditional_edges(
            "handle_misunderstanding",
            self._check_misunderstanding_threshold,
            {
                "redirect_to_theory": "redirect_to_theory",
                "repeat_question": "ask_question",
                "continue": "continue_to_next_question"
            }
        )

        # Partial correct → continue
        workflow.add_edge("handle_partial_correct", "continue_to_next_question")

        # Faultless → extension question → continue
        workflow.add_edge("handle_faultless", "ask_extension_question")
        workflow.add_edge("ask_extension_question", "continue_to_next_question")

        # Continue to next question or end
        workflow.add_conditional_edges(
            "continue_to_next_question",
            self._check_if_exercise_complete,
            {
                "continue": "ask_question",
                "end": "end_exercise"
            }
        )

        # Terminal nodes
        workflow.add_edge("ask_question", END)
        workflow.add_edge("end_exercise", END)
        workflow.add_edge("redirect_to_theory", END)

        return workflow.compile()

    def _build_lesson_graph(self) -> StateGraph:
        """Build the exact graph structure from your node-breakdown.md"""
        workflow = StateGraph(LessonConversationState)

        # All nodes from node-breakdown.md specification
        workflow.add_node("read_config", self._read_all_config_info)
        workflow.add_node("greet_student", self._greet_student)
        workflow.add_node("ask_question", self._ask_questions)
        workflow.add_node("process_response", self._process_response)
        workflow.add_node("no_response_received", self._no_response_received)
        workflow.add_node("end_exercise", self._end_of_exercise)
        workflow.add_node("save_score", self._save_score_to_database)

        # Response category handling nodes (categories 1, 2, 3 from breakdown)
        workflow.add_node("handle_misunderstanding", self._handle_misunderstanding)
        workflow.add_node("handle_partial_correct", self._handle_partial_correct)
        workflow.add_node("handle_faultless", self._handle_faultless)
        workflow.add_node("ask_extension_question", self._ask_extension_question)
        workflow.add_node("redirect_to_theory", self._redirect_to_theory)
        workflow.add_node("continue_to_next_question", self._continue_to_next_question)

        # Entry point
        workflow.set_entry_point("read_config")

        # Initialization flow: read_config → greet_student → ask_question
        workflow.add_edge("read_config", "greet_student")
        workflow.add_edge("greet_student", "ask_question")

        # For initialization, stop after asking first question
        # Response processing will be handled in separate graph invocation
        workflow.add_edge("ask_question", END)

        # Route after processing response based on category (categories 1, 2, 3)
        workflow.add_conditional_edges(
            "process_response",
            self._route_by_response_category,
            {
                "misunderstanding": "handle_misunderstanding",      # Category 1
                "partial_correct": "handle_partial_correct",       # Category 2
                "faultless": "handle_faultless"                    # Category 3
            }
        )

        # Category 1 (misunderstanding) flow
        workflow.add_conditional_edges(
            "handle_misunderstanding",
            self._check_misunderstanding_threshold,
            {
                "redirect_to_theory": "redirect_to_theory",        # 3 misunderstandings
                "repeat_question": "ask_question",                 # Repeat more slowly
                "continue": "continue_to_next_question"             # Move on
            }
        )

        # Category 2 (partial correct) flow - correct and move to next
        workflow.add_edge("handle_partial_correct", "continue_to_next_question")

        # Category 3 (faultless) flow - ask extension question
        workflow.add_edge("handle_faultless", "ask_extension_question")
        workflow.add_edge("ask_extension_question", "continue_to_next_question")

        # Continue to next question flow
        workflow.add_conditional_edges(
            "continue_to_next_question",
            self._check_if_exercise_complete,
            {
                "continue": "ask_question",                        # More questions
                "end": "end_exercise"                              # All done
            }
        )

        # No response handling
        workflow.add_edge("no_response_received", "ask_question")

        # End conditions
        workflow.add_edge("end_exercise", "save_score")
        workflow.add_edge("save_score", END)
        workflow.add_edge("redirect_to_theory", END)

        return workflow.compile()

    # ===== NODE IMPLEMENTATIONS =====

    async def _read_all_config_info(self, state: LessonConversationState) -> LessonConversationState:
        """Read all config from JSON document and initialize state"""
        config = state["lesson_config"]

        if config:
            # config is now a dict, not a Pydantic model
            print(f"[CONFIG] Loaded lesson: {config.get('lesson_aim', 'Unknown')}")
            ai_instructions = config.get('aiInstructions', {})
            instructions_count = len(ai_instructions.get('instructions', [])) if ai_instructions else 0
            print(f"[CONFIG] Instructions: {instructions_count}")
        else:
            print(f"[CONFIG] Warning: lesson_config is None")

        # Return only the fields that this node actually initializes
        return {
            "current_question_index": 0,
            "consecutive_misunderstandings": 0,
            "asked_french_translation": False,
            "repeat_attempts_current_question": 0,
            "extension_question_asked": False,
            "extension_question": None,
            "should_continue": True,
            "is_complete": False
        }

    async def _greet_student(self, state: LessonConversationState) -> LessonConversationState:
        """Use specific greeting and presentation instructions from JSON"""
        config = state["lesson_config"]
        greeting_parts = []

        # Use specific greeting from ai_instructions.greeting
        ai_instructions = config.get("aiInstructions", {})
        if ai_instructions and ai_instructions.get("greeting"):
            base_greeting = ai_instructions.get("greeting")
            print(f"[GREETING] Using custom greeting: {base_greeting}")
        else:
            # Default greeting with lesson context
            lesson_aim = config.get("lesson_aim", "English")
            base_greeting = f"Hello! Today we'll be practicing {lesson_aim}."

        # Add presentation instructions if specified
        if ai_instructions and ai_instructions.get("presentation"):
            base_greeting += f" {ai_instructions.get('presentation')}"
            print(f"[GREETING] Added presentation: {ai_instructions.get('presentation')}")

        # Add lesson context
        if config.get("prompt") and not ai_instructions.get("greeting"):
            base_greeting += f" {config.get('prompt')}"

        # Add general instruction guidance
        if ai_instructions and ai_instructions.get("instructions"):
            for instruction in ai_instructions.get("instructions", []):
                if "greeting" in instruction.lower() and not ai_instructions.get("greeting"):
                    greeting_parts.append(instruction)

        if greeting_parts:
            base_greeting += " " + " ".join(greeting_parts)

        return {
            "agent_message": base_greeting,
            "messages": [{"role": "assistant", "content": base_greeting}]
        }

    async def _ask_questions(self, state: LessonConversationState) -> LessonConversationState:
        """Ask questions with question-specific instructions"""
        idx = state["current_question_index"]

        if idx >= len(state["questions"]):
            state["is_complete"] = True
            return state

        question = state["questions"][idx]
        config = state["lesson_config"]

        # Start with the base question
        question_text = question.text

        # Apply question-specific instructions from ai_instructions
        ai_instructions = config.get("aiInstructions", {})
        if ai_instructions and ai_instructions.get("question_specific_instructions"):
            for instruction in ai_instructions.get("question_specific_instructions", []):
                question_text += f" {instruction}"
                print(f"[QUESTION] Applied specific instruction: {instruction}")

        # Apply general question instructions
        if ai_instructions and ai_instructions.get("instructions"):
            for instruction in ai_instructions.get("instructions", []):
                if "question_specific" in instruction.lower():
                    question_text += f" {instruction}"

        # Handle repeat attempts (from misunderstanding flow)
        if state["repeat_attempts_current_question"] > 0:
            if state["repeat_attempts_current_question"] <= 2:
                question_text = f"Let me repeat that more slowly: {question_text}"
                print(f"[QUESTION] Repeating more slowly (attempt {state['repeat_attempts_current_question']})")
            else:
                # Offer French translation after 2 failed attempts
                french_translation = question.translation if question.translation else "[French translation needed]"
                question_text = f"Would you like me to ask in French? {french_translation}"
                print(f"[QUESTION] Offering French translation")

        agent_message = f"Question {idx + 1}: {question_text}"

        return {
            "agent_message": agent_message,
            "messages": [{"role": "assistant", "content": agent_message}]
        }

    async def _process_response(self, state: LessonConversationState) -> LessonConversationState:
        """Process response strictly according to ai_instructions.process_user_answer_instructions"""
        config = state["lesson_config"]
        question = state["questions"][state["current_question_index"]]
        student_answer = state["student_response"]

        # Get processing instructions from specific field
        processing_instructions = []
        ai_instructions = config.get("aiInstructions", {})
        if ai_instructions:
            # Use specific process_user_answer_instructions
            if ai_instructions.get("process_user_answer_instructions"):
                processing_instructions.extend(ai_instructions.get("process_user_answer_instructions", []))
                print(f"[PROCESS] Using {len(processing_instructions)} specific answer processing instructions")

            # Also check general instructions for processing guidance
            for instr in ai_instructions.get("instructions", []):
                if "process_user_answer" in instr.lower() or "assess" in instr.lower():
                    processing_instructions.append(instr)

        # Validate answer with grammar service using all instructions
        validation = await self.grammar_service.validate_answer(
            question=question.text,
            student_answer=student_answer,
            expected_answer=question.expected_answer,
            personality=config.get("aiVoiceConfig", {}).get("personality", "friendly_teacher"),
            level=config.get("level", "beginner"),
            lesson_aim=config.get("lesson_aim", "practice"),
            hints=question.hints,
            user_language=config.get("user_language", "english"),
            custom_instructions=processing_instructions
        )

        # Categorize response using strict 3-tier system from node breakdown
        category = self._categorize_response_strict(student_answer, question, validation, config)
        state["response_category"] = category

        # Calculate score exactly as specified (category 1=0, category 2=0.5, category 3=1)
        score = {"misunderstanding": 0.0, "partial_correct": 0.5, "faultless": 1.0}[category]

        # Add extension bonus (+1 point) if extension question was answered correctly
        if state.get("extension_question_asked") and category == "faultless":
            score += 1.0
            print(f"[PROCESS] Extension question bonus applied: +1.0")

        print(f"[PROCESS] Response categorized as: {category}, Score: {score}")
        print(f"[PROCESS] Processing instructions applied: {processing_instructions}")

        return {
            "response_category": category,
            "question_scores": [score],  # Will be added to existing list
            "current_score": score      # Will be added to existing total
        }

    def _categorize_response_strict(self, student_answer: str, question: Question, validation, config) -> str:
        """Strict categorization according to node-breakdown.md 3-tier system"""

        # Apply any specific categorization rules from processing instructions
        ai_instructions = config.get("aiInstructions", {})
        if ai_instructions and ai_instructions.get("process_user_answer_instructions"):
            for instruction in ai_instructions.get("process_user_answer_instructions", []):
                # Custom categorization logic based on instruction
                if "strict grading" in instruction.lower():
                    # More stringent criteria
                    if validation.grammar_score < 0.3:
                        return "misunderstanding"
                    elif validation.grammar_score > 0.9 and len(validation.corrections) == 0:
                        return "faultless"
                    else:
                        return "partial_correct"

        # Category 1: Complete misunderstanding
        # (answer is not relevant, bears no relation to the question asked)
        if (not student_answer.strip() or
            len(student_answer.split()) < 2 or  # Too short
            validation.grammar_score < 0.2 or   # Too low quality
            validation.is_too_confused):        # Grammar service says too confused
            return "misunderstanding"

        # Category 3: Faultless response
        # (perfect grammar, appropriate content, complete answer)
        if (validation.is_correct and
            validation.grammar_score >= 0.85 and
            len(validation.corrections) == 0 and
            len(student_answer.split()) >= 4):  # Complete sentence requirement
            return "faultless"

        # Category 2: Some grammar/tense wrong or word order wrong, missing words
        # (partially correct but with errors)
        return "partial_correct"

    async def _handle_misunderstanding(self, state: LessonConversationState) -> LessonConversationState:
        """Handle complete misunderstanding according to your rules"""
        new_consecutive = state["consecutive_misunderstandings"] + 1
        new_repeat_attempts = state["repeat_attempts_current_question"] + 1

        if new_repeat_attempts <= 2:
            # Repeat more slowly x2 attempts
            agent_message = "Let me repeat that question more slowly."
            asked_french = state["asked_french_translation"]
        else:
            # Offer French translation
            agent_message = "Would you like me to repeat the question in French?"
            asked_french = True

        return {
            "consecutive_misunderstandings": new_consecutive,
            "misunderstanding_count": 1,  # Will be added to existing count
            "repeat_attempts_current_question": new_repeat_attempts,
            "agent_message": agent_message,
            "asked_french_translation": asked_french,
            "messages": [{"role": "assistant", "content": agent_message}]
        }

    async def _handle_partial_correct(self, state: LessonConversationState) -> LessonConversationState:
        """Handle partial correct (Category 2): repeat their answer but correct it"""
        question = state["questions"][state["current_question_index"]]
        student_answer = state["student_response"]

        # Get correction from grammar service
        validation = await self.grammar_service.validate_answer(
            question=question.text,
            student_answer=student_answer,
            expected_answer=question.expected_answer
        )

        correction = await self.grammar_service.format_correction(validation)

        # "repeat their answer but correct it (emphasise corrected section of sentence)"
        agent_message = f"You said: '{student_answer}'. Here's the correction: {correction}"

        print(f"[PARTIAL_CORRECT] Correcting: '{student_answer}' → '{correction}'")

        return {
            "agent_message": agent_message,
            "messages": [{"role": "assistant", "content": agent_message}],
            "repeat_attempts_current_question": 0  # Reset for next question
        }

    async def _handle_faultless(self, state: LessonConversationState) -> LessonConversationState:
        """Handle faultless response (Category 3): ask extension question from level above"""
        current_level = state["lesson_config"].get("level", "a1")
        current_question = state["questions"][state["current_question_index"]]

        # Generate extension question from level above using same topic
        extension_question = self._generate_extension_question(current_question, current_level)

        agent_message = f"Excellent answer! {extension_question}"

        print(f"[FAULTLESS] Generated extension question for {current_level} → next level")

        return {
            "extension_question": extension_question,
            "extension_question_asked": True,
            "agent_message": agent_message,
            "messages": [{"role": "assistant", "content": agent_message}],
            "repeat_attempts_current_question": 0  # Reset for next question
        }

    def _generate_extension_question(self, base_question: Question, current_level: str) -> str:
        """Generate extension question from level above using same topic"""
        # Level progression mapping
        level_progression = {"a1": "a2", "a2": "b1", "b1": "b2", "b2": "c1", "c1": "c2"}
        next_level = level_progression.get(current_level.lower(), current_level)

        # Generate more complex question based on same topic
        topic = base_question.topic
        if topic == "past_tense" or "yesterday" in base_question.text.lower():
            return f"Great! Now explain why you chose to do that yesterday instead of something else. What influenced your decision?"
        elif topic == "activities":
            return f"Perfect! Now describe how that activity made you feel and whether you would recommend it to a friend."
        else:
            return f"Excellent! Now at {next_level} level: Can you explain your reasoning behind that answer in more detail?"

    # ===== ROUTING FUNCTIONS =====

    def _check_user_response(self, state: LessonConversationState) -> str:
        """Check if user has responded (from node-breakdown.md conditional edge)"""
        # Check if exercise is already complete first
        if state["current_question_index"] >= len(state["questions"]):
            return "exercise_complete"

        # Check if user provided a response
        if state.get("student_response") and state["student_response"].strip():
            return "response_received"
        else:
            return "no_response"

    def _route_by_response_category(self, state: LessonConversationState) -> str:
        """Route based on response category (categories 1, 2, 3 from breakdown)"""
        return state["response_category"]

    def _check_misunderstanding_threshold(self, state: LessonConversationState) -> str:
        """Check if should redirect to theory (3 complete misunderstandings)"""
        if state["consecutive_misunderstandings"] >= 3:
            return "redirect_to_theory"
        elif state["repeat_attempts_current_question"] <= 2:
            return "repeat_question"  # Repeat more slowly x2 attempts
        else:
            return "continue"  # Move to next question

    def _check_if_exercise_complete(self, state: LessonConversationState) -> str:
        """Check if all questions completed"""
        return "end" if state["current_question_index"] >= len(state["questions"]) else "continue"

    # ===== UTILITY NODES =====

    async def _no_response_received(self, state: LessonConversationState) -> LessonConversationState:
        """Handle no response"""
        state["agent_message"] = "I didn't hear your response. Could you please try again?"
        return state

    async def _ask_extension_question(self, state: LessonConversationState) -> LessonConversationState:
        """Ask the prepared extension question"""
        state["current_question_index"] += 1  # Move to next after extension
        state["repeat_attempts_current_question"] = 0
        return state

    async def _end_of_exercise(self, state: LessonConversationState) -> LessonConversationState:
        """Give user final score and make encouraging comment (from node-breakdown.md)"""
        question_scores = state.get("question_scores", [])
        total_score = state.get("current_score", 0.0)
        total_questions = len(state["questions"])

        # Calculate percentage
        max_possible = total_questions  # Each question worth 1 point + possible extension bonuses
        percentage = (total_score / max_possible) * 100 if max_possible > 0 else 0

        # Create encouraging comment based on performance
        if percentage >= 80:
            encouragement = "Excellent work! You've mastered this topic."
        elif percentage >= 60:
            encouragement = "Good job! You're making great progress."
        else:
            encouragement = "Keep practicing! You're learning and that's what matters."

        final_message = f"Congratulations! You've completed the exercise. Final score: {total_score:.1f}/{max_possible} ({percentage:.1f}%). {encouragement}"

        print(f"[END_EXERCISE] Final score: {total_score}, Questions: {total_questions}, Percentage: {percentage:.1f}%")

        return {
            "agent_message": final_message,
            "is_complete": True,
            "should_continue": False,
            "messages": [{"role": "assistant", "content": final_message}]
        }

    async def _save_score_to_database(self, state: LessonConversationState) -> LessonConversationState:
        """Save score to database (stub with printout)"""
        print(f"[DATABASE] Saving score for session {state['session_id']}")
        print(f"[DATABASE] Student: {state['student_id']}")
        print(f"[DATABASE] Final score: {state['current_score']}")
        print(f"[DATABASE] Question scores: {state['question_scores']}")

        # TODO: Implement actual database save
        return state

    async def _redirect_to_theory(self, state: LessonConversationState) -> LessonConversationState:
        """Redirect to theory section (after 3 misunderstandings)"""
        lesson_config = state["lesson_config"]
        theory_message = f"It looks like you might benefit from reviewing the theory for {lesson_config.get('lesson_aim', 'this lesson')} first. I'm directing you to the theory section."

        print(f"[REDIRECT] Sending student to theory section after 3 misunderstandings")

        return {
            "agent_message": theory_message,
            "should_continue": False,
            "is_complete": True,
            "messages": [{"role": "assistant", "content": theory_message}]
        }

    async def _continue_to_next_question(self, state: LessonConversationState) -> LessonConversationState:
        """Continue to next question (from node-breakdown.md flow)"""
        new_index = state["current_question_index"] + 1

        print(f"[CONTINUE] Moving from question {state['current_question_index'] + 1} to question {new_index + 1}")

        return {
            "current_question_index": new_index,
            "repeat_attempts_current_question": 0,
            "consecutive_misunderstandings": 0,  # Reset consecutive count per question
            "student_response": "",  # Clear previous response
            "extension_question_asked": False,   # Reset extension question state
            "extension_question": None
        }