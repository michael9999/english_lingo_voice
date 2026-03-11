#!/usr/bin/env python3
"""Test script for the LessonDrivenVoiceAgent"""

import json
import asyncio
from agents.lesson_driven_voice_agent import LessonDrivenVoiceAgent, LessonConversationState
from models.schemas import ExerciseConfig, AIInstructions, AIVoiceConfig, ScoringCriteria, Question


async def test_lesson_agent():
    """Test the lesson agent with actual JSON configuration"""

    # Load the test JSON
    with open('/home/administrator/lingoflow/english_exercises/exercises/english/french/test_cinema/speaking/a1/6eme/future_continuous/conversation-speaking-a1-6eme-speaking-1.json') as f:
        lesson_data = json.load(f)

    print("🧪 Testing LessonDrivenVoiceAgent")
    print("=" * 50)

    # Parse configuration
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
        category=lesson_data.get('category'),
        templateName=lesson_data.get('templateName'),
        aiVoiceConfig=ai_voice_config,
        scoringCriteria=scoring_criteria,
        aiInstructions=ai_instructions
    )

    # Convert questions to Question objects
    questions = []
    for i, q in enumerate(lesson_data['questions']):
        expected_topics = q.get('expectedTopics', [])
        topic = expected_topics[0] if expected_topics else 'general'

        question = Question(
            id=q.get('id', i+1),
            text=q.get('text', ''),
            expected_answer=q.get('expected_answer', ''),
            topic=topic,
            difficulty='easy',  # Based on A1 level
            translation=q.get('translation'),
            hints=q.get('hints', []),
            expectedTopics=expected_topics
        )
        questions.append(question)

    print(f"📄 Loaded lesson: {exercise_config.lesson_aim}")
    print(f"🎯 Custom greeting: '{ai_instructions.greeting}'")
    print(f"🔧 Questions: {len(questions)}")

    # Create mock services (None for testing)
    agent = LessonDrivenVoiceAgent(None, None, None)

    # Create initial state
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

    print("\n🚀 Testing agent flow...")

    try:
        # Test config reading
        state = await agent._read_all_config_info(lesson_state)
        print("✅ Config reading successful")

        # Test greeting
        state = await agent._greet_student(state)
        print(f"✅ Greeting: '{state['agent_message']}'")

        # Test asking first question
        state = await agent._ask_questions(state)
        print(f"✅ First question: '{state['agent_message']}'")

        print(f"\n📊 Final state:")
        print(f"   Current question index: {state['current_question_index']}")
        print(f"   Score: {state['current_score']}")
        print(f"   Is complete: {state['is_complete']}")
        print(f"   Messages: {len(state['messages'])}")

        print("\n🎉 All tests passed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_lesson_agent())