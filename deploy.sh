#!/bin/bash

# LingoFlow Voice API Deployment Script

set -e  # Exit on any error

echo "🚀 Starting LingoFlow Voice API deployment..."

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Creating from .env.production template..."
    cp .env.production .env
    echo "📝 Please edit .env file with your API keys before continuing."
    echo "Required variables:"
    echo "  - ELEVENLABS_API_KEY"
    echo "  - OPENAI_API_KEY"
    echo "  - API_KEY (for securing your API)"
    read -p "Press Enter after updating .env file..."
fi

# Validate required environment variables
echo "🔍 Validating environment variables..."
source .env

if [ -z "$ELEVENLABS_API_KEY" ] || [ "$ELEVENLABS_API_KEY" = "your_elevenlabs_api_key" ]; then
    echo "❌ ELEVENLABS_API_KEY not set properly in .env"
    exit 1
fi

if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" = "your_openai_api_key" ]; then
    echo "❌ OPENAI_API_KEY not set properly in .env"
    exit 1
fi

if [ -z "$API_KEY" ] || [ "$API_KEY" = "your_production_api_key_here_please_change_this" ]; then
    echo "❌ API_KEY not set properly in .env - please set a secure API key"
    exit 1
fi

echo "✅ Environment validation passed"

# Build and start the container
echo "🏗️  Building Docker image..."
docker-compose down 2>/dev/null || true
docker-compose build --no-cache

echo "🎬 Starting Voice API container..."
docker-compose up -d

# Wait for health check
echo "⏳ Waiting for API to become healthy..."
sleep 10

max_attempts=30
attempt=1

while [ $attempt -le $max_attempts ]; do
    if curl -f http://localhost:8001/health >/dev/null 2>&1; then
        echo "✅ Voice API is healthy and running!"
        break
    fi

    if [ $attempt -eq $max_attempts ]; then
        echo "❌ Health check failed after $max_attempts attempts"
        echo "🔍 Checking logs:"
        docker-compose logs voice-api
        exit 1
    fi

    echo "⏳ Attempt $attempt/$max_attempts - waiting for health check..."
    sleep 5
    ((attempt++))
done

# Display deployment information
echo ""
echo "🎉 Deployment completed successfully!"
echo ""
echo "📋 Service Information:"
echo "  Local URL: http://localhost:8001"
echo "  API Docs:  http://localhost:8001/docs"
echo "  Health:    http://localhost:8001/health"
echo ""
echo "🔧 Next steps:"
echo "  1. Update nginx configuration:"
echo "     cp /home/administrator/projects/api-staging/nginx/production-with-voice.conf /home/administrator/projects/api-staging/nginx/production.conf"
echo "     sudo systemctl reload nginx"
echo ""
echo "  2. Your frontend (lingoflow.fr) can access the API at:"
echo "     https://lilleup.com/api/voice/"
echo ""
echo "🎤 Voice API Endpoints:"
echo "  POST /api/voice/start-session   - Start conversation"
echo "  WS   /api/voice/stream/{id}     - WebSocket for voice chat"
echo "  GET  /api/voice/voices          - List available voices"
echo ""
echo "📊 Monitoring:"
echo "  docker-compose logs voice-api   - View logs"
echo "  docker-compose ps               - Check status"
echo "  docker-compose down             - Stop service"
echo ""