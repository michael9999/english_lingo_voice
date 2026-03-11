# Voice AI Instructions Flow

This document explains where and how the AI instructions are generated in the voice1 service.

## Flow Diagram

```mermaid
flowchart TD
    A[Frontend sends exercise_data] --> B[main.py: /api/voice/start-session]
    B --> C[VoiceAgent.start_session]
    C --> D[_greet_student - Initial greeting]
    D --> E[_ask_question - Ask questions]
    E --> F[Student responds via WebSocket]
    F --> G[_validate_response]
    G --> H{Correct?}
    H -->|Yes| I[_praise_correct]
    H -->|No| J[_correct_answer → GrammarService]
```

---

## Key Instruction Locations

### 1. Greeting (`agents/voice_agent.py` lines 128-145)

Uses `custom_greeting` from frontend if provided, otherwise uses default:

```python
greeting = (
    "Hello! Welcome to your English practice session. "
    "Today we'll work on improving your grammar skills. "
    f"I have {len(state['questions'])} questions for you. "
    "For each question, please answer in a complete sentence. "
    "I'll provide feedback and help you improve. "
    "Let's get started!"
)
```

### 2. Question Asking (`agents/voice_agent.py` lines 147-165)

```python
message = f"Question {idx + 1}: {question.text}"
```

### 3. Grammar Validation LLM Prompt (`services/grammar_service.py` lines 39-66)

This is the main AI instruction sent to GPT-4o-mini:

```python
prompt = f"""You are an English grammar teacher using implicit correction methodology.
A student was asked a question and gave an answer.

Question: {question}
Expected answer: {expected_answer}
Student's answer: {student_answer}
{f"Context: {context}" if context else ""}

Analyze the student's answer:

1. Is it grammatically correct? (yes/no)
2. Is the response too confused or unclear to correct? (if yes, we'll ask them to repeat more slowly)
3. If correctable, provide the corrected version of what the student ACTUALLY SAID (not the expected answer, but their sentence with grammar fixes)

Respond in JSON format:
{{
    "is_correct": true/false,
    "is_too_confused": true/false,
    "mistakes": ["mistake 1", "mistake 2"],
    "corrected_answer": "the corrected version of the student's actual sentence",
    "feedback": "If too confused, say 'too confused'. Otherwise leave empty."
}}

IMPORTANT:
- If is_too_confused is true, set feedback to "too confused"
- Be lenient with minor variations that are grammatically acceptable
- The corrected_answer should be the student's sentence with grammar fixes, not necessarily the expected answer
- Focus on grammatical correctness"""
```

### 4. Correction Formatting (`services/grammar_service.py` lines 137-153)

Uses implicit correction style:

```python
# If too confused
return "I didn't quite catch that. Could you please repeat that more slowly?"

# Normal correction - implicit style
return f"{validation.expected_answer}, good"
```

### 5. Praise Generation (`services/grammar_service.py` lines 103-135)

Randomly selects praise based on difficulty:

```python
praise_options = {
    "easy": ["Great job!", "Well done!", "That's correct!", "Excellent!", "Perfect!"],
    "medium": ["Great work!", "Well done!", "Excellent answer!", "That's right!", "Nicely done!", "You got it!"],
    "hard": ["Excellent work!", "Outstanding!", "That's a perfect answer!", "Brilliant!", "You nailed it!", "Impressive!"]
}
```

### 6. Session Conclusion (`agents/voice_agent.py` lines 307-334)

Uses `custom_closing` from frontend if provided, otherwise:

```python
conclusion = (
    f"Great job! You've completed the session. "
    f"Your final score is {score} out of {total}, "
    f"that's {percentage:.0f}%! "
)

if percentage >= 80:
    conclusion += "Excellent work! Keep practicing!"
elif percentage >= 60:
    conclusion += "Good effort! Keep improving!"
else:
    conclusion += "Keep practicing, you're getting better!"
```

---

## Frontend Customization

The frontend can customize the greeting/closing via the `exercise_data` object sent to `/api/voice/start-session`:

- `exercise_data.prompt` → becomes the custom greeting
- `exercise_data.lesson_aim` → used in greeting context
- `exercise_data.questions` → the questions to ask
- `exercise_data.aiVoiceConfig` → personality and speaking speed settings

Example from frontend (`hooks/useVoiceAgent.ts`):

```javascript
body.exercise_data = {
  ...exerciseData,
  ai_instructions: {
    task: "Conduct a speaking exercise conversation",
    objective: exerciseData.lesson_aim,
    conversation_prompt: exerciseData.prompt,
    personality: exerciseData.aiVoiceConfig?.personality || "friendly_teacher",
    speaking_speed: exerciseData.aiVoiceConfig?.speakingSpeed || "normal",
    instructions: [
      "Ask each question in the questions array in sequence",
      "Wait for student response before moving to next question",
      "Use the hints if the student struggles",
      "Provide feedback based on the scoring criteria",
      "Keep the conversation natural and encouraging",
      `Ask all ${exerciseData.questions?.length || 0} questions before ending`
    ]
  }
};
```

The `ai_instructions.instructions` array is now passed to the GrammarService LLM prompt, allowing custom behavior per exercise.

Example custom instructions:
```json
"instructions": [
  "Focus on past tense verb usage",
  "Be extra patient with pronunciation errors",
  "Encourage longer responses",
  "Use simpler vocabulary if student seems confused"
]
```
