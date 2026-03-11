# Voice AI Configuration Options

This document lists all configurable factors that can be used to customize the Voice AI's behavior.

---

## 1. Frontend Input (exercise_data)

These are sent from the frontend via `/api/voice/start-session`:

### Session Start Request Body

| Field | Type | Description | Currently Used? |
|-------|------|-------------|-----------------|
| `student_id` | string | Unique identifier for the student | ✅ Yes |
| `questions` | Question[] | Direct list of questions (fallback) | ✅ Yes |
| `template_name` | string | Name of predefined template (fallback) | ✅ Yes |
| `exercise_data` | object | Full exercise configuration (preferred) | ✅ Yes |

### exercise_data Object

| Field | Type | Description | Currently Used? |
|-------|------|-------------|-----------------|
| `id` | string | Exercise identifier | ❌ Logged only |
| `prompt` | string | Conversation context/prompt → becomes custom greeting | ✅ Yes |
| `lesson_aim` | string | Learning objective (e.g., "past_tense_verbs") | ❌ Passed but not used |
| `templateName` | string | Template name for reference | ✅ Yes |
| `questions` | Question[] | Questions to ask the student | ✅ Yes |
| `aiVoiceConfig` | object | AI personality settings | ❌ Passed but not used |
| `scoringCriteria` | object | Weights for grammar/pronunciation/fluency | ❌ Not used |
| `target_language` | string | Language being learned | ❌ Not used |
| `user_language` | string | Student's native language | ❌ Not used |
| `level` | string | Difficulty level (a1, a2, b1, etc.) | ❌ Not used |

### questions Array Items

| Field | Type | Description | Currently Used? |
|-------|------|-------------|-----------------|
| `id` | number | Question ID | ✅ Yes |
| `text` | string | The question text to speak | ✅ Yes |
| `translation` | string | Translation in user's language | ❌ Not used |
| `expectedTopics` | string[] | Topics the answer should cover → first becomes `topic` | ✅ Partially |
| `hints` | string[] | Hints to help the student | ❌ Not used |
| `expected_answer` | string | Expected answer for validation | ✅ Yes (if provided) |
| `difficulty` | string | "easy" \| "medium" \| "hard" | ✅ Yes (defaults to "medium") |

### aiVoiceConfig Object

| Field | Type | Description | Currently Used? |
|-------|------|-------------|-----------------|
| `personality` | string | AI personality (e.g., "friendly_teacher") | ❌ Passed but not used |
| `speakingSpeed` | string | "slow" \| "normal" \| "fast" | ❌ Passed but not used |

### ai_instructions Object (added by frontend)

| Field | Type | Description | Currently Used? |
|-------|------|-------------|-----------------|
| `task` | string | Task description | ❌ Not used |
| `objective` | string | Learning objective | ❌ Not used |
| `conversation_prompt` | string | Conversation context | ❌ Not used |
| `personality` | string | AI personality | ❌ Not used |
| `speaking_speed` | string | Speaking speed | ❌ Not used |
| `instructions` | string[] | Array of instruction strings | ❌ Not used |

---

## 2. Environment Variables (.env)

These configure the backend service:

### Server Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `ENVIRONMENT` | "development" | "development" or "production" |
| `DEBUG` | false | Enable debug mode |
| `HOST` | "0.0.0.0" | Server host |
| `PORT` | 8000 | Server port |

### API Security

| Variable | Default | Description |
|----------|---------|-------------|
| `API_KEY` | "" | API key for authentication |
| `CORS_ORIGINS` | "http://localhost:3000,..." | Allowed CORS origins |

### Voice Services

| Variable | Default | Description |
|----------|---------|-------------|
| `ELEVENLABS_API_KEY` | "" | ElevenLabs TTS API key |
| `ELEVENLABS_VOICE_ID` | "EXAVITQu4vr4xnSDxMaL" | Voice ID (Sarah by default) |
| `OPENAI_API_KEY` | "" | OpenAI API key for grammar validation |

### VAD (Voice Activity Detection)

| Variable | Default | Description |
|----------|---------|-------------|
| `MIN_SILENCE_DURATION` | 0.450 | Minimum silence before processing (seconds) |
| `MAX_SILENCE_DURATION` | 0.800 | Maximum silence before forcing process (seconds) |
| `MIN_SPEECH_DURATION` | 0.300 | Minimum speech duration to process (seconds) |

### Storage

| Variable | Default | Description |
|----------|---------|-------------|
| `STORAGE_API_URL` | "http://localhost:8001/api/store" | URL for storing interactions |
| `STORAGE_API_KEY` | "" | Storage API key |

---

## 3. Hardcoded Settings

These are set in code and require code changes to modify:

### GrammarService (services/grammar_service.py)

| Setting | Value | Location |
|---------|-------|----------|
| OpenAI Model | `gpt-4o-mini` | Line 17 |
| Temperature | `0.3` | Line 76 |
| Correction Style | Implicit ("corrected answer, good") | Line 153 |

### SpeechService (services/speech_service.py)

| Setting | Value | Location |
|---------|-------|----------|
| TTS Model | `eleven_turbo_v2_5` | Line 26 |
| Default Voice | `EXAVITQu4vr4xnSDxMaL` (Sarah) | Line 25 |

### VoiceAgent (agents/voice_agent.py)

| Setting | Value | Location |
|---------|-------|----------|
| Default greeting | "Hello! Welcome to your English practice session..." | Lines 134-141 |
| Default closing | Score-based feedback message | Lines 313-329 |
| Validation method | Strict exact match comparison | Line 195 |

---

## 4. What's NOT Currently Used (Opportunities)

These fields are passed from frontend but not utilized:

| Field | Potential Use |
|-------|---------------|
| `aiVoiceConfig.personality` | Adjust AI tone/style in prompts |
| `aiVoiceConfig.speakingSpeed` | Adjust ElevenLabs speed parameter |
| `scoringCriteria` | Weight grammar/pronunciation/fluency in validation |
| `hints` | Provide hints when student struggles |
| `translation` | Show translation when student needs help |
| `user_language` | Provide bilingual support |
| `level` | Adjust difficulty of feedback |
| `ai_instructions` | Pass custom instructions to LLM |

---

## 5. Example Complete Configuration

```json
{
  "student_id": "student-123",
  "exercise_data": {
    "id": "speaking-exercise-1",
    "prompt": "Have a conversation about what you did yesterday",
    "lesson_aim": "past_tense_verbs",
    "templateName": "Irregular past tense verbs",
    "target_language": "english",
    "user_language": "french",
    "level": "a1",
    "aiVoiceConfig": {
      "personality": "friendly_teacher",
      "speakingSpeed": "slow"
    },
    "questions": [
      {
        "id": 1,
        "text": "What did you do yesterday?",
        "translation": "Qu'est-ce que tu as fait hier ?",
        "expectedTopics": ["activities", "past_events"],
        "hints": ["I went...", "I played...", "I ate..."],
        "expected_answer": "",
        "difficulty": "medium"
      }
    ],
    "scoringCriteria": {
      "grammar": 0.4,
      "pronunciation": 0.3,
      "fluency": 0.3
    }
  }
}
```
