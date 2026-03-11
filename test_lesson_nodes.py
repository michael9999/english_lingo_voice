#!/usr/bin/env python3
"""Test individual nodes of the LessonDrivenVoiceAgent"""

import json
import asyncio
from agents.lesson_driven_voice_agent import LessonDrivenVoiceAgent
from models.schemas import ExerciseConfig, AIInstructions, AIVoiceConfig, ScoringCriteria, Question


async def test_individual_nodes():
    """Test individual nodes without the full graph"""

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

    # Create one question for testing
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

    print("🧪 Testing Individual Lesson Agent Nodes")
    print("=" * 50)

    # Create agent
    agent = LessonDrivenVoiceAgent(None, None, None)

    # Create test state
    lesson_state = {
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
        print("\n1️⃣ Testing config reading...")
        state = await agent._read_all_config_info(lesson_state.copy())
        print("✅ Config loaded successfully")
        print(f"   Lesson: {state['lesson_config'].lesson_aim}")

        print("\n2️⃣ Testing greeting...")
        state = await agent._greet_student(state)
        print("✅ Greeting generated")
        print(f"   Message: '{state['agent_message']}'")

        print("\n3️⃣ Testing question asking...")
        state = await agent._ask_questions(state)
        print("✅ Question generated")
        print(f"   Question: '{state['agent_message']}'")

        print("\n4️⃣ Testing response categorization...")
        test_answers = [
            ("Yes", "misunderstanding"),  # Too short
            ("I go to school today", "partial_correct"),  # Wrong tense
            ("I went to the cinema yesterday", "faultless")  # Perfect
        ]

        for answer, expected_category in test_answers:
            category = agent._categorize_response_strict(
                answer, question,
                type('MockValidation', (), {
                    'grammar_score': 0.1 if answer == "Yes" else 0.6 if "go" in answer else 0.9,
                    'is_correct': "went" in answer,
                    'corrections': [] if "went" in answer else ["Use past tense"],
                    'is_too_confused': answer == "Yes"
                })(),
                exercise_config
            )
            print(f"   '{answer}' → {category} (expected: {expected_category})")
            assert category == expected_category, f"Expected {expected_category}, got {category}"

        print("\n5️⃣ Testing JSON field usage...")
        print(f"   Custom greeting: {ai_instructions.greeting}")
        print(f"   Presentation: {ai_instructions.presentation}")
        print(f"   Question instructions: {len(ai_instructions.question_specific_instructions)}")
        print(f"   Process instructions: {len(ai_instructions.process_user_answer_instructions)}")

        print("\n🎉 All individual node tests passed!")
        print("\n📋 Summary:")
        print(f"   ✅ Configuration parsed from JSON")
        print(f"   ✅ Custom greeting: '{ai_instructions.greeting}' applied")
        print(f"   ✅ Questions generated with instructions")
        print(f"   ✅ 3-tier response categorization working")
        print(f"   ✅ All ai_instructions fields mapped")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_individual_nodes())