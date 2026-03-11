# Voice AI: Used vs Unused Configuration Fields

Quick reference showing which configuration options are actually used by the backend.

---

## Currently Used ✅

| Field | Where Used | Purpose |
|-------|------------|---------|
| `student_id` | Session state | Identifies the student |
| `prompt` | `_greet_student()` | Becomes custom greeting |
| `templateName` | Session state | Reference name for template |
| `questions[].id` | Session state | Question identifier |
| `questions[].text` | `_ask_question()` | The question spoken to student |
| `questions[].expectedTopics[0]` | Converted to `topic` | First topic used as category |
| `questions[].difficulty` | `generate_praise()` | Adjusts praise messages |
| `questions[].expected_answer` | `_validate_response()` | Used for answer validation |
| `ELEVENLABS_VOICE_ID` | `SpeechService` | Voice used for TTS |
| `MIN_SILENCE_DURATION` | VAD | When to finalize speech |
| `MAX_SILENCE_DURATION` | VAD | Force finalize threshold |
| `MIN_SPEECH_DURATION` | VAD | Ignore too-short speech |

---

## Not Used ❌ (Passed but Ignored)

| Field | Potential Use |
|-------|---------------|
| `aiVoiceConfig.personality` | Could adjust AI tone in LLM prompts |
| `aiVoiceConfig.speakingSpeed` | Could adjust ElevenLabs `stability`/`speed` |
| `hints[]` | Could provide hints when student struggles |
| `translation` | Could show translation for struggling students |
| `scoringCriteria` | Could weight grammar/pronunciation/fluency |
| `ai_instructions` | Could pass custom instructions to LLM |
| `user_language` | Could provide bilingual support |
| `target_language` | Could adjust language expectations |
| `level` | Could adjust feedback complexity |
| `lesson_aim` | Could focus validation on specific grammar |
| `category` | Could change conversation style |
| `local_curriculum_level` | Could adjust to curriculum standards |

---

## Visual Summary

```
Frontend sends:                    Backend uses:
─────────────────                  ─────────────
student_id ──────────────────────► student_id ✅
prompt ──────────────────────────► custom_greeting ✅
templateName ────────────────────► conversation_template ✅
questions[].text ────────────────► question text ✅
questions[].expectedTopics[0] ───► topic ✅
questions[].difficulty ──────────► praise level ✅
questions[].expected_answer ─────► validation ✅

aiVoiceConfig.personality ───────► ❌ ignored
aiVoiceConfig.speakingSpeed ─────► ❌ ignored
hints[] ─────────────────────────► ❌ ignored
translation ─────────────────────► ❌ ignored
scoringCriteria ─────────────────► ❌ ignored
ai_instructions ─────────────────► ❌ ignored
user_language ───────────────────► ❌ ignored
level ───────────────────────────► ❌ ignored
lesson_aim ──────────────────────► ❌ ignored
```

---

## Priority Features to Implement

1. **`aiVoiceConfig.speakingSpeed`** - Easy win, just pass to ElevenLabs
2. **`hints[]`** - Provide when student gives confused response
3. **`aiVoiceConfig.personality`** - Inject into GrammarService system prompt
4. **`translation`** - Show when student asks for help
5. **`scoringCriteria`** - Use weights in final score calculation
