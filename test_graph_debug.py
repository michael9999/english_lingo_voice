#!/usr/bin/env python3
"""Debug the LangGraph state issues"""

import json
import asyncio
from agents.lesson_driven_voice_agent import LessonDrivenVoiceAgent
from models.schemas import ExerciseConfig, AIInstructions, AIVoiceConfig, ScoringCriteria, Question


class MockGrammarService:
    async def validate_answer(self, **kwargs):
        from models.schemas import GrammarValidation
        return GrammarValidation(
            is_correct=True,
            corrections=[],
            feedback="Good job!",
            student_answer=kwargs.get('student_answer', ''),
            expected_answer=kwargs.get('expected_answer', ''),
            is_too_confused=False,
            grammar_score=0.9
        )

    async def format_correction(self, validation):
        return "Excellent work!"


async def test_step_by_step():
    """Test the agent step by step to isolate the issue"""

    # Load lesson data
    with open('/home/administrator/lingoflow/english_exercises/exercises/english/french/test_cinema/speaking/a1/6eme/future_continuous/conversation-speaking-a1-6eme-speaking-1.json') as f:
        lesson_data = json.load(f)

    # Setup configuration
    ai_voice_config = AIVoiceConfig(**lesson_data['aiVoiceConfig'])
    scoring_criteria = ScoringCriteria(**lesson_data['scoringCriteria'])
    ai_instructions = AIInstructions(**lesson_data['ai_instructions'])

    exercise_config = ExerciseConfig(
        id=lesson_data['id'],
        lesson_aim=lesson_data['lesson_aim'],
        prompt=lesson_data['prompt'],
        target_language=lesson_data['target_language'],
        user_language=lesson_data['user_language'],
        level=lesson_data['level'],
        aiVoiceConfig=ai_voice_config,
        scoringCriteria=scoring_criteria,
        aiInstructions=ai_instructions
    )

    # Create one question
    question = Question(
        id=1,
        text="What did you do yesterday?",
        expected_answer="",
        topic='past_tense',
        difficulty='easy',
        translation="Qu'est-ce que tu as fait hier ?",
        hints=["I went...", "I played...", "I ate..."],
        expectedTopics=["activities", "past_events"]
    )

    print("🔍 Testing LangGraph State Management Step by Step")
    print("=" * 60)

    # Create agent
    mock_grammar_service = MockGrammarService()
    agent = LessonDrivenVoiceAgent(mock_grammar_service, None, None)

    # Create minimal initial state
    initial_state = {
        "session_id": "test-session-123",
        "student_id": "test-student",
        "lesson_config": exercise_config,
        "questions": [question],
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

    try:
        print("🔧 Testing individual node functions...")

        print("\n1️⃣ Testing _read_all_config_info...")
        config_updates = await agent._read_all_config_info(initial_state)
        state1 = {**initial_state, **config_updates}  # Simulate LangGraph merge
        print(f"✅ Config node passed")

        print("\n2️⃣ Testing _greet_student...")
        greet_updates = await agent._greet_student(state1)
        state2 = {**state1, **greet_updates}  # Simulate LangGraph merge
        print(f"✅ Greeting: '{state2['agent_message']}'")

        print("\n3️⃣ Testing _ask_questions...")
        question_updates = await agent._ask_questions(state2)
        state3 = {**state2, **question_updates}  # Simulate LangGraph merge
        print(f"✅ Question: '{state3['agent_message']}'")

        print("\n4️⃣ Testing response processing...")
        state3["student_response"] = "I went to the cinema yesterday"
        response_updates = await agent._process_response(state3)
        state4 = {**state3, **response_updates}  # Simulate LangGraph merge
        print(f"✅ Response processed: category={state4['response_category']}, score={state4.get('current_score', 0)}")

        print("\n🎉 All individual node tests successful!")

        print("\n🔍 Now testing LangGraph execution...")

        # Try minimal graph invocation - just run one step
        try:
            # Use graph.invoke with just the initialization
            state = await agent.graph.ainvoke(initial_state)
            print("✅ LangGraph execution successful!")
            print(f"   Final message: '{state.get('agent_message', 'No message')}'")

        except Exception as graph_error:
            print(f"❌ LangGraph error: {graph_error}")
            print("\n🔧 This confirms the issue is in the graph state management")
            print("   Multiple nodes are trying to write to the same state keys")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_step_by_step())