# Secure LingoFlow Voice API Deployment

## 🔒 **Security Features**

✅ **No secrets in Docker images**
✅ **Runtime secret injection via Docker Swarm**
✅ **Encrypted secrets at rest and in transit**
✅ **Least privilege access**
✅ **Separation of config vs secrets**

## 🚀 **Quick Deployment**

### 1. **Automated Deployment (Recommended)**
```bash
./deploy-secure.sh
```

### 2. **Manual Deployment**
```bash
# Initialize Docker Swarm
docker swarm init

# Create secrets
echo "your_elevenlabs_key" | docker secret create elevenlabs_api_key -
echo "your_openai_key" | docker secret create openai_api_key -
echo "your_secure_api_key" | docker secret create api_key -
echo "optional_storage_key" | docker secret create storage_api_key -

# Deploy stack
docker stack deploy -c docker-compose.secure.yml lingoflow
```

## 🔍 **Verification**

```bash
# Check deployment
docker stack services lingoflow
docker service logs lingoflow_voice-api -f

# Test endpoints
curl http://localhost:8001/health
curl http://localhost:8001/docs
```

## 🔧 **Management**

```bash
# View secrets (metadata only)
docker secret ls

# Scale service
docker service scale lingoflow_voice-api=2

# Update deployment
docker stack deploy -c docker-compose.secure.yml lingoflow

# Remove deployment
docker stack rm lingoflow
```

## 🔄 **Development vs Production**

| Environment | Secret Source | Docker Mode |
|-------------|---------------|-------------|
| Development | `.env` file | Regular compose |
| Production | Docker Secrets | Swarm mode |

## 🚨 **Security Best Practices**

- ✅ Secrets stored in Docker's encrypted key-value store
- ✅ Secrets mounted as files in `/run/secrets/`
- ✅ No secrets in environment variables
- ✅ Non-root container user
- ✅ Minimal base image
- ✅ Health checks enabled
- ✅ Resource limits (can be added)

## 🌐 **Integration with Nginx**

Once deployed, update your nginx configuration:

```nginx
location /api/voice/ {
    proxy_pass http://localhost:8001/api/voice/;
    # ... other proxy settings
}
```

## 📋 **Required Secrets**

| Secret Name | Purpose | Required |
|-------------|---------|----------|
| `elevenlabs_api_key` | Text-to-speech | Yes |
| `openai_api_key` | Speech-to-text & LLM | Yes |
| `api_key` | API authentication | Yes |
| `storage_api_key` | External storage | No |