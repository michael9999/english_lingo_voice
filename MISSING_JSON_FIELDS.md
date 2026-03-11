# Missing JSON Fields for Voice AI Configuration

The code has been updated to use all configuration from the JSON file. Below are the fields that should be included in the exercise JSON for full functionality.

---

## Required Fields

These fields are essential for the voice AI to function:

| Field | Type | Example | Description |
|-------|------|---------|-------------|
| `questions` | array | See below | Array of question objects |
| `questions[].id` | number | `1` | Unique question ID |
| `questions[].text` | string | `"What did you do yesterday?"` | Question to ask the student |

---

## Recommended Fields (Now Used)

These fields are now actively used by the backend:

| Field | Type | Example | Default | Description |
|-------|------|---------|---------|-------------|
| `prompt` | string | `"Have a conversation about yesterday"` | `"the topic"` | Used in custom greeting |
| `lesson_aim` | string | `"past_tense_verbs"` | `null` | Focus area for grammar validation |
| `level` | string | `"a1"` | `"a1"` | CEFR level (a1-c2), affects feedback style |
| `user_language` | string | `"french"` | `"french"` | Student's native language |
| `target_language` | string | `"english"` | `"english"` | Language being learned |
| `aiVoiceConfig.personality` | string | `"friendly_teacher"` | `"friendly_teacher"` | AI personality style |
| `aiVoiceConfig.speakingSpeed` | string | `"slow"` | `"normal"` | TTS speed: slow/normal/fast |
| `aiVoiceConfig.voice_id` | string | `"EXAVITQu4vr4xnSDxMaL"` | env default | ElevenLabs voice ID |
| `scoringCriteria.grammar` | number | `0.4` | `0.4` | Weight for grammar in final score |
| `scoringCriteria.pronunciation` | number | `0.3` | `0.3` | Weight for pronunciation (TODO) |
| `scoringCriteria.fluency` | number | `0.3` | `0.3` | Weight for fluency (TODO) |
| `questions[].hints` | array | `["I went...", "I played..."]` | `[]` | Hints passed to LLM for context |
| `questions[].translation` | string | `"Qu'est-ce que tu as fait?"` | `null` | Translation (available for future use) |
| `questions[].expectedTopics` | array | `["activities", "past_events"]` | `[]` | First one becomes topic |
| `questions[].expected_answer` | string | `""` | `""` | For validation (if applicable) |

---

## Personality Options

Available values for `aiVoiceConfig.personality`:

| Value | Behavior |
|-------|----------|
| `friendly_teacher` | Warm, encouraging, supportive. Uses positive reinforcement. |
| `strict_teacher` | Precise, focused on accuracy. Points out all errors clearly. |
| `casual_friend` | Relaxed, conversational. Keeps feedback light and friendly. |
| `patient_tutor` | Very patient and thorough. Explains errors in detail. |

---

## Speaking Speed Options

Available values for `aiVoiceConfig.speakingSpeed`:

| Value | ElevenLabs Settings |
|-------|---------------------|
| `slow` | stability=0.7, similarity_boost=0.6 |
| `normal` | stability=0.5, similarity_boost=0.75 |
| `fast` | stability=0.3, similarity_boost=0.85 |

---

## Level Mappings

The `level` field affects:
1. **Feedback complexity** - Simpler vocabulary for A1/A2
2. **Question difficulty** - Mapped to easy/medium/hard
3. **LLM instructions** - Different guidance per level

| Level | Difficulty | LLM Instruction |
|-------|------------|-----------------|
| `a1` | easy | Simple vocabulary, short sentences, very encouraging |
| `a2` | easy | Basic vocabulary, explain errors simply |
| `b1` | medium | Intermediate vocabulary, more detailed feedback |
| `b2` | medium | Advanced vocabulary, thorough corrections |
| `c1` | hard | Sophisticated language, focus on nuance |
| `c2` | hard | Native-level, focus on perfection |

---

## Complete Example JSON

```json
{
  "id": "exercises_english_french_conversation-speaking-a1-6eme-speaking-1",
  "prompt": "Have a conversation about what you did yesterday",
  "lesson_aim": "past_tense_verbs",
  "target_language": "english",
  "user_language": "french",
  "level": "a1",
  "category": "conversation",
  "templateName": "Irregular past tense verbs",
  "aiVoiceConfig": {
    "personality": "friendly_teacher",
    "speakingSpeed": "slow",
    "voice_id": null
  },
  "scoringCriteria": {
    "grammar": 0.4,
    "pronunciation": 0.3,
    "fluency": 0.3
  },
  "questions": [
    {
      "id": 1,
      "text": "What did you do yesterday?",
      "translation": "Qu'est-ce que tu as fait hier ?",
      "expectedTopics": ["activities", "past_events"],
      "hints": ["I went...", "I played...", "I ate..."],
      "expected_answer": ""
    },
    {
      "id": 2,
      "text": "Did you have breakfast this morning?",
      "translation": "As-tu pris ton petit-déjeuner ce matin ?",
      "expectedTopics": ["food", "morning_routine"],
      "hints": ["Yes, I had...", "No, I didn't..."],
      "expected_answer": ""
    }
  ]
}
```

---

## Not Yet Implemented (TODO)

These fields are parsed but not fully implemented:

| Field | Status | Notes |
|-------|--------|-------|
| `scoringCriteria.pronunciation` | ⏳ Parsed | Uses grammar score as proxy |
| `scoringCriteria.fluency` | ⏳ Parsed | Uses grammar score as proxy |
| `questions[].translation` | ⏳ Stored | Could be shown when student struggles |

---

## Fields from Frontend Not Used

These are sent by the frontend but currently ignored:

| Field | Reason |
|-------|--------|
| `ai_instructions` | Backend has its own instruction logic |
| `basic_type` | Only exercises supported |
| `file_name` | Not needed at runtime |
| `order` | Frontend handles ordering |
| `exercise_type` | Assumed to be "speaking" |
| `local_curriculum_level` | Could be used for localization |
