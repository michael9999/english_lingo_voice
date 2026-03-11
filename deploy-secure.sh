#!/bin/bash

# Secure deployment script for LingoFlow Voice API
# Uses Docker Swarm and Docker Secrets

set -e

echo "🔒 Starting secure deployment of LingoFlow Voice API..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Docker Swarm is initialized
if ! docker info | grep -q "Swarm: active"; then
    echo -e "${YELLOW}⚠️  Docker Swarm not initialized. Initializing...${NC}"
    docker swarm init
    echo -e "${GREEN}✅ Docker Swarm initialized${NC}"
fi

# Function to create secret safely
create_secret() {
    local secret_name=$1
    local secret_prompt=$2

    if docker secret ls | grep -q "^$secret_name "; then
        echo -e "${YELLOW}⚠️  Secret '$secret_name' already exists. Skipping...${NC}"
        return 0
    fi

    echo -e "${YELLOW}🔑 Creating secret: $secret_name${NC}"
    read -sp "$secret_prompt: " secret_value
    echo

    if [ -z "$secret_value" ]; then
        echo -e "${RED}❌ Secret value cannot be empty${NC}"
        return 1
    fi

    echo "$secret_value" | docker secret create "$secret_name" -
    echo -e "${GREEN}✅ Secret '$secret_name' created${NC}"
}

echo "📝 Creating Docker secrets..."

# Create required secrets
create_secret "ELEVENLABS_API_KEY" "Enter ElevenLabs API Key"
create_secret "OPENAI_API_KEY" "Enter OpenAI API Key"
create_secret "api_key" "Enter Production API Key (for securing your API)"
create_secret "storage_api_key" "Enter Storage API Key (optional, press Enter to skip)"

# Create additional secrets for WordPress and Cloudflare R2
create_secret "wp_auth_token" "Enter WordPress Auth Token"
create_secret "r2_access_key_id" "Enter Cloudflare R2 Access Key ID"
create_secret "r2_secret_access_key" "Enter Cloudflare R2 Secret Access Key"
create_secret "next_public_api_key" "Enter Next.js Public API Key"

echo -e "\n🏗️  Building and deploying application..."

# Build the image
docker build -f Dockerfile.secure -t lingoflow-voice-api:secure .

# Deploy the stack
docker stack deploy -c docker-compose.secure.yml lingoflow

# Wait for deployment
echo "⏳ Waiting for deployment to be ready..."
sleep 10

# Check deployment status
echo -e "\n📊 Deployment Status:"
docker stack services lingoflow

echo -e "\n🔍 Container Status:"
docker ps --filter "label=com.docker.swarm.service.name=lingoflow_voice-api" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Test health endpoint
echo -e "\n🩺 Testing health endpoint..."
sleep 5

if curl -f -s http://localhost:8001/health > /dev/null; then
    echo -e "${GREEN}✅ Health check passed${NC}"
else
    echo -e "${RED}❌ Health check failed${NC}"
    echo "Check logs with: docker service logs lingoflow_voice-api"
fi

echo -e "\n🎉 Deployment complete!"
echo -e "📋 Management commands:"
echo "  View logs:     docker service logs lingoflow_voice-api -f"
echo "  Scale service: docker service scale lingoflow_voice-api=2"
echo "  Update stack:  docker stack deploy -c docker-compose.secure.yml lingoflow"
echo "  Remove stack:  docker stack rm lingoflow"
echo ""
echo "🌐 API endpoints:"
echo "  Health:        http://localhost:8001/health"
echo "  API Docs:      http://localhost:8001/docs"
echo "  Voice API:     http://localhost:8001/api/voice/"