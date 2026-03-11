# LingoFlow Voice API - Production Deployment

This directory contains a production-ready FastAPI voice application for LingoFlow, containerized with Docker and configured for nginx reverse proxy.

## Quick Start

1. **Configure Environment Variables**:
   ```bash
   cp .env.production .env
   # Edit .env with your API keys
   ```

2. **Deploy**:
   ```bash
   ./deploy.sh
   ```

3. **Update Nginx**:
   ```bash
   # Backup current config
   cp /home/administrator/projects/api-staging/nginx/production.conf /home/administrator/projects/api-staging/nginx/production.conf.backup

   # Apply new config
   cp /home/administrator/projects/api-staging/nginx/production-with-voice.conf /home/administrator/projects/api-staging/nginx/production.conf

   # Reload nginx
   sudo systemctl reload nginx
   ```

## Architecture

- **Container**: Runs on port 8001 (mapped from internal 8000)
- **Nginx Route**: `/api/voice/` → `http://host.docker.internal:8001/api/voice/`
- **Frontend Access**: `https://lilleup.com/api/voice/` from `lingoflow.fr`

## Key Features

- ✅ FastAPI with WebSocket support for real-time voice chat
- ✅ ElevenLabs TTS with streaming audio
- ✅ OpenAI Whisper for speech-to-text
- ✅ LangGraph agent for conversation flow
- ✅ CORS configured for lingoflow.fr
- ✅ Docker containerization with health checks
- ✅ Production-ready nginx configuration

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/voice/start-session` | Start new conversation session |
| GET | `/api/voice/session/{id}` | Get session state |
| WS | `/api/voice/stream/{id}` | Real-time voice interaction |
| GET | `/api/voice/voices` | List available TTS voices |
| GET | `/health` | Health check |

## Frontend Integration

From your React frontend at `lingoflow.fr`, you can access the API:

```javascript
// Start a session
const response = await fetch('https://lilleup.com/api/voice/start-session', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-API-Key': 'your-api-key'
  },
  body: JSON.stringify({
    student_id: 'user123',
    questions: [...]
  })
});

// Connect to WebSocket
const ws = new WebSocket('wss://lilleup.com/api/voice/stream/session-id');
```

## Monitoring

```bash
# Check status
docker-compose ps

# View logs
docker-compose logs voice-api

# Restart if needed
docker-compose restart voice-api

# Stop service
docker-compose down
```

## Security

- API key authentication required (set in .env)
- CORS restricted to lingoflow.fr
- SSL termination at nginx
- Non-root container user
- Health checks enabled

## Troubleshooting

1. **Container won't start**: Check API keys in .env file
2. **Health check fails**: Check logs with `docker-compose logs voice-api`
3. **CORS errors**: Verify nginx configuration and reload
4. **Audio not working**: Ensure ElevenLabs API key is valid