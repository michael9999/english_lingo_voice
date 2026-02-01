# Quick Start Guide

## 1. Install Dependencies

```bash
cd /home/stums/Documents/English2025/Development/ai_api
pip install -r requirements.txt
```

## 2. Set Up Environment

```bash
cp .env.example .env
```

Edit `.env` and add your API keys:
```env
ELEVENLABS_API_KEY=sk_...
OPENAI_API_KEY=sk-...
```

## 3. Run the Server

```bash
python main.py
```

The server will start at `http://localhost:8000`

## 4. Test the API

### Check if server is running:
```bash
curl http://localhost:8000/
```

### Get available voices:
```bash
curl http://localhost:8000/api/voice/voices
```

### Test TTS:
```bash
curl -X POST "http://localhost:8000/api/voice/tts?text=Hello" --output test.mp3
```

### Start a session:
```bash
curl -X POST http://localhost:8000/api/voice/start-session \
  -H "Content-Type: application/json" \
  -d '{
    "student_id": "test_student",
    "questions": [
      {
        "id": 1,
        "text": "What ___ your name?",
        "expected_answer": "is",
        "topic": "verb_to_be",
        "difficulty": "easy"
      },
      {
        "id": 2,
        "text": "She ___ to school every day.",
        "expected_answer": "goes",
        "topic": "present_simple",
        "difficulty": "easy"
      }
    ]
  }'
```

This will return a session_id that you can use to connect via WebSocket.

## 5. View API Documentation

Open your browser and go to:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Next Steps

1. Copy the `session_id` from the start-session response
2. Use it to connect to the WebSocket endpoint from your frontend
3. Send audio or text messages to interact with the agent

## Sample Questions

Here's a complete set of questions you can use:

```json
{
  "student_id": "student123",
  "questions": [
    {
      "id": 1,
      "text": "What ___ your name?",
      "expected_answer": "is",
      "topic": "verb_to_be",
      "difficulty": "easy"
    },
    {
      "id": 2,
      "text": "They ___ playing soccer now.",
      "expected_answer": "are",
      "topic": "present_continuous",
      "difficulty": "easy"
    },
    {
      "id": 3,
      "text": "I ___ to Paris last year.",
      "expected_answer": "went",
      "topic": "past_simple",
      "difficulty": "medium"
    },
    {
      "id": 4,
      "text": "She ___ studied English for 5 years.",
      "expected_answer": "has",
      "topic": "present_perfect",
      "difficulty": "medium"
    },
    {
      "id": 5,
      "text": "If I ___ rich, I would travel the world.",
      "expected_answer": "were",
      "topic": "conditional",
      "difficulty": "hard"
    }
  ]
}
```

## Troubleshooting

### Import errors
Make sure you're in the `ai_api` directory when running Python:
```bash
cd /home/stums/Documents/English2025/Development/ai_api
python main.py
```

### Missing API keys
Check that `.env` file exists and contains valid API keys.

### Port already in use
Change the port in `main.py` or kill the process using port 8000:
```bash
lsof -ti:8000 | xargs kill -9
```
