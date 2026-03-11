# Docker Secrets Management Commands

## Initialize Docker Swarm (required for secrets)
```bash
docker swarm init
```

## Create Secrets
```bash
# ElevenLabs API Key
echo "your_elevenlabs_api_key" | docker secret create elevenlabs_api_key -

# OpenAI API Key
echo "your_openai_api_key" | docker secret create openai_api_key -

# Production API Key (for securing your API)
echo "your_secure_production_api_key" | docker secret create api_key -

# Storage API Key (optional)
echo "your_storage_api_key" | docker secret create storage_api_key -
```

## Create Secrets from Files
```bash
# If you have secret files
docker secret create elevenlabs_api_key /path/to/elevenlabs_key.txt
docker secret create openai_api_key /path/to/openai_key.txt
```

## Manage Secrets
```bash
# List all secrets
docker secret ls

# Inspect secret (shows metadata only, not the actual secret)
docker secret inspect elevenlabs_api_key

# Remove secret (only if not in use)
docker secret rm elevenlabs_api_key

# Update secret (remove and recreate)
docker secret rm elevenlabs_api_key
echo "new_api_key" | docker secret create elevenlabs_api_key -
```

## Deploy Application
```bash
# Deploy with secrets
docker stack deploy -c docker-compose.secure.yml lingoflow

# Or use the automated script
./deploy-secure.sh
```

## Monitor Deployment
```bash
# Check stack status
docker stack ls
docker stack services lingoflow

# View container logs
docker service logs lingoflow_voice-api -f

# Check running containers
docker ps --filter "label=com.docker.swarm.service.name=lingoflow_voice-api"
```

## Scale and Update
```bash
# Scale service
docker service scale lingoflow_voice-api=2

# Update service with new image
docker service update --image lingoflow-voice-api:latest lingoflow_voice-api

# Rolling update
docker stack deploy -c docker-compose.secure.yml lingoflow
```

## Cleanup
```bash
# Remove stack
docker stack rm lingoflow

# Remove secrets (only when not in use)
docker secret rm elevenlabs_api_key openai_api_key api_key storage_api_key

# Leave swarm (removes all secrets and services)
docker swarm leave --force
```

## Security Best Practices
- Secrets are encrypted at rest and in transit
- Only containers with explicit access can read secrets
- Secrets are mounted as files in `/run/secrets/`
- Secrets are never stored in images or environment variables
- Use external secrets for production deployment