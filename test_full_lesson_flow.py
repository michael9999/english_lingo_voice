#!/usr/bin/env python3
"""Test full conversation flow with LessonDrivenVoiceAgent"""

import json
import asyncio
from agents.lesson_driven_voice_agent import LessonDrivenVoiceAgent
from models.schemas import ExerciseConfig, AIInstructions, AIVoiceConfig, ScoringCriteria, Question


class MockGrammarService:
    """Mock grammar service for testing"""
    async def validate_answer(self, **kwargs):
        from models.schemas import GrammarValidation
        student_answer = kwargs.get('student_answer', '')

        # Simple mock validation
        if len(student_answer.split()) < 3:
            return GrammarValidation(
                is_correct=False,
                corrections=["Please use a complete sentence"],
                feedback="Too short",
                student_answer=student_answer,
                expected_answer=kwargs.get('expected_answer', ''),
                is_too_confused=True,
                grammar_score=0.1
            )
        elif "went" in student_answer.lower() or "played" in student_answer.lower():
            return GrammarValidation(
                is_correct=True,
                corrections=[],
                feedback="Great use of past tense!",
                student_answer=student_answer,
                expected_answer=kwargs.get('expected_answer', ''),
                is_too_confused=False,
                grammar_score=0.9
            )
        else:
            return GrammarValidation(
                is_correct=False,
                corrections=["Try using past tense verbs"],
                feedback="Good attempt, but check your tenses",
                student_answer=student_answer,
                expected_answer=kwargs.get('expected_answer', ''),
                is_too_confused=False,
                grammar_score=0.6
            )

    async def format_correction(self, validation):
        if validation.is_correct:
            return "Excellent answer!"
        elif validation.is_too_confused:
            return "Let me help you with that. " + " ".join(validation.corrections)
        else:
            return f"Good try! {validation.feedback}. " + " ".join(validation.corrections)


async def test_conversation_flow():
    """Test a complete conversation flow"""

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

    # Create questions
    questions = []
    for i, q in enumerate(lesson_data['questions'][:2]):  # Just test first 2 questions
        question = Question(
            id=q.get('id', i+1),
            text=q.get('text', ''),
            expected_answer=q.get('expected_answer', ''),
            topic='past_tense',
            difficulty='easy',
            translation=q.get('translation'),
            hints=q.get('hints', []),
            expectedTopics=q.get('expectedTopics', [])
        )
        questions.append(question)

    print("🧪 Testing Full Conversation Flow")
    print("=" * 50)

    # Create agent with mock service
    mock_grammar_service = MockGrammarService()
    agent = LessonDrivenVoiceAgent(mock_grammar_service, None, None)

    # Initial state
    lesson_state = {
        "session_id": "test-session-123",
        "student_id": "test-student",
        "lesson_config": exercise_config,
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

    # Test conversation flow
    try:
        print("\n1️⃣ Initializing session...")
        state = await agent.graph.ainvoke(lesson_state)
        print(f"Agent: {state['agent_message']}")

        print("\n2️⃣ Student responds with bad answer...")
        state['student_response'] = "Yes"  # Too short - should trigger misunderstanding
        state = await agent.graph.ainvoke(state)
        print(f"Agent: {state['agent_message']}")
        print(f"Category: {state['response_category']}")
        print(f"Score: {state['current_score']}")

        print("\n3️⃣ Student tries again with good answer...")
        state['student_response'] = "I went to the cinema yesterday"
        state = await agent.graph.ainvoke(state)
        print(f"Agent: {state['agent_message']}")
        print(f"Category: {state['response_category']}")
        print(f"Score: {state['current_score']}")

        print(f"\n📊 Final Results:")
        print(f"   Questions answered: {len(state['question_scores'])}")
        print(f"   Question scores: {state['question_scores']}")
        print(f"   Total score: {state['current_score']}")
        print(f"   Current question index: {state['current_question_index']}")
        print(f"   Messages exchanged: {len(state['messages'])}")

        print("\n🎉 Conversation flow test completed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_conversation_flow())