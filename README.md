# AI Voice Agent API

FastAPI backend for the English learning voice agent with LangGraph orchestration and ElevenLabs TTS.

## Features

- 🎯 **LangGraph Agent**: Intelligent conversation flow with state management
- 🗣️ **ElevenLabs TTS**: High-quality text-to-speech with streaming support
- 🎤 **OpenAI Whisper**: Accurate speech-to-text transcription
- ✅ **Grammar Validation**: LLM-powered grammatical correctness checking
- 📊 **Real-time Feedback**: Instant corrections and praise
- 💾 **Storage Integration**: API stub for persisting student interactions
- 🔄 **WebSocket Streaming**: Real-time bidirectional audio/text communication

## Project Structure

```
ai_api/
├── main.py                      # FastAPI application with WebSocket endpoints
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
├── agents/
│   └── voice_agent.py          # LangGraph agent with conversation flow
├── services/
│   ├── speech_service.py       # ElevenLabs TTS + OpenAI Whisper STT
│   ├── grammar_service.py      # LLM-based grammar validation
│   └── storage_service.py      # API stub for data persistence
└── models/
    └── schemas.py              # Pydantic models and schemas
```

## Setup

### 1. Install Dependencies

```bash
cd ai_api
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy the example environment file and fill in your API keys:

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

```env
ELEVENLABS_API_KEY=your_elevenlabs_api_key
OPENAI_API_KEY=your_openai_api_key
```

### 3. Run the Server

```bash
python main.py
```

Or using uvicorn directly:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

## API Documentation

Once the server is running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Key Endpoints

### REST Endpoints

- `POST /api/voice/start-session` - Start a new conversation session
- `GET /api/voice/session/{session_id}` - Get session state
- `POST /api/voice/tts` - Convert text to speech (testing)
- `GET /api/voice/voices` - List available ElevenLabs voices
- `GET /api/sessions/active` - List active sessions (debugging)

### WebSocket Endpoint

- `WS /api/voice/stream/{session_id}` - Real-time voice interaction

## WebSocket Protocol

### Client → Server Messages

**Send Audio:**
```json
{
  "type": "audio",
  "content": "hex_encoded_audio_bytes"
}
```

**Send Text (for testing):**
```json
{
  "type": "text",
  "content": "student's text response"
}
```

**Ping:**
```json
{
  "type": "ping",
  "content": "keep-alive"
}
```

### Server → Client Messages

**Transcript of student speech:**
```json
{
  "type": "transcript",
  "content": "what the student said",
  "metadata": {"role": "user"}
}
```

**Agent's text response:**
```json
{
  "type": "text",
  "content": "agent's response text",
  "metadata": {"role": "assistant"}
}
```

**Word timings for real-time display:**
```json
{
  "type": "word_timings",
  "content": "[{\"word\": \"Hello\", \"start\": 0.0, \"end\": 0.4}]"
}
```

**Agent's audio response:**
```json
{
  "type": "audio",
  "content": "hex_encoded_mp3_bytes",
  "metadata": {"format": "mp3"}
}
```

**Current question:**
```json
{
  "type": "question",
  "content": "What ___ your name?",
  "metadata": {
    "id": 1,
    "topic": "verb_to_be",
    "difficulty": "easy"
  }
}
```

**Session status:**
```json
{
  "type": "status",
  "content": "complete",
  "metadata": {
    "score": 8,
    "total": 10
  }
}
```

## LangGraph Conversation Flow

```
START
  ↓
GREET (Welcome student, explain objective)
  ↓
ASK_QUESTION (Present current question)
  ↓
VALIDATE_RESPONSE (Check grammar with LLM)
  ↓
  ├─ If correct → PRAISE → NEXT_QUESTION
  ├─ If incorrect → CORRECT → NEXT_QUESTION
  └─ If repeat requested → ASK_QUESTION
  ↓
NEXT_QUESTION
  ↓
  ├─ More questions → ASK_QUESTION
  └─ All done → CONCLUDE (Final score)
  ↓
END
```

## Example Usage

### 1. Start a Session

```python
import requests

response = requests.post("http://localhost:8000/api/voice/start-session", json={
    "student_id": "student123",
    "questions": [
        {
            "id": 1,
            "text": "What ___ your name?",
            "expected_answer": "is",
            "topic": "verb_to_be",
            "difficulty": "easy"
        }
    ]
})

session = response.json()
session_id = session["session_id"]
```

### 2. Connect to WebSocket

```javascript
const ws = new WebSocket(`ws://localhost:8000/api/voice/stream/${sessionId}`);

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);

  switch(message.type) {
    case 'text':
      console.log('Agent:', message.content);
      break;
    case 'audio':
      // Play audio
      const audioBytes = hexToBytes(message.content);
      playAudio(audioBytes);
      break;
    case 'word_timings':
      // Display words in real-time
      const timings = JSON.parse(message.content);
      animateWords(timings);
      break;
  }
};
```

## ElevenLabs Voice Selection

To use a different voice:

1. List available voices:
```bash
curl http://localhost:8000/api/voice/voices
```

2. Set `ELEVENLABS_VOICE_ID` in `.env` to your preferred voice ID

Popular voices:
- `EXAVITQu4vr4xnSDxMaL` - Sarah (default, clear and friendly)
- `21m00Tcm4TlvDq8ikWAM` - Rachel (professional)
- `AZnzlk1XvdvUeBnXmlld` - Domi (warm and educational)

## Storage Integration

The storage service (`services/storage_service.py`) includes a stub for saving student interactions to an external API.

Configure in `.env`:
```env
STORAGE_API_URL=https://your-api.com/store
STORAGE_API_KEY=your_api_key
```

The service will POST interaction data after each question validation.

For local development, interactions are also saved to `logs/interactions_{session_id}.jsonl`

## Testing

### Test TTS Only

```bash
curl -X POST "http://localhost:8000/api/voice/tts?text=Hello%20world" \
  --output test.mp3
```

### Test with Text Input (No Audio)

Connect to WebSocket and send text messages instead of audio for easier testing.

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ELEVENLABS_API_KEY` | Yes | Your ElevenLabs API key |
| `OPENAI_API_KEY` | Yes | Your OpenAI API key (for Whisper & grammar) |
| `ELEVENLABS_VOICE_ID` | No | Voice ID (default: Sarah) |
| `STORAGE_API_URL` | No | External storage API endpoint |
| `STORAGE_API_KEY` | No | Storage API authentication key |

## Troubleshooting

### "ELEVENLABS_API_KEY not set"
Make sure you've created a `.env` file with your API key.

### Audio not streaming
Check that your audio is properly encoded as hex string before sending.

### Grammar validation errors
Ensure `OPENAI_API_KEY` is set correctly.

### CORS errors from frontend
The API allows requests from `localhost:3000` and `localhost:3001`. Update CORS settings in `main.py` if needed.

## Next Steps

1. Integrate with the Next.js frontend (`trial1/app/aivoice_trial`)
2. Create Phaser 3 game component for visual question display
3. Implement microphone recording in React
4. Add audio playback with real-time text animation
5. Connect to your storage API for persistence

## License

MIT
