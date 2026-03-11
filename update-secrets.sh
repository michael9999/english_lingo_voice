#!/bin/bash

# Script to update Docker secrets for LingoFlow Voice API
# Run this script to delete existing secrets and create new ones

set -e

echo "🔐 LingoFlow Voice API - Secret Management Script"
echo "================================================"
echo

# Function to create a secret
create_secret() {
    local secret_name=$1
    local prompt_text=$2

    echo -n "$prompt_text: "
    read -s secret_value
    echo

    if [ -z "$secret_value" ]; then
        echo "❌ Error: Empty value provided for $secret_name"
        exit 1
    fi

    echo "$secret_value" | docker secret create "$secret_name" - 2>/dev/null
    if [ $? -eq 0 ]; then
        echo "✅ Created secret: $secret_name"
    else
        echo "❌ Failed to create secret: $secret_name"
        exit 1
    fi
    echo
}

# Remove existing secrets
echo "🗑️  Removing existing secrets..."
docker secret rm elevenlabs_api_key openai_api_key api_key storage_api_key wp_auth_token r2_access_key_id r2_secret_access_key 2>/dev/null || true
echo "✅ Existing secrets removed"
echo

# Create new secrets
echo "📝 Creating new secrets..."
echo "Please enter the secret values when prompted:"
echo

create_secret "elevenlabs_api_key" "Enter ElevenLabs API key"
create_secret "openai_api_key" "Enter OpenAI API key"
create_secret "api_key" "Enter API key"
create_secret "storage_api_key" "Enter Storage API key"
create_secret "wp_auth_token" "Enter WordPress auth token"
create_secret "r2_access_key_id" "Enter R2 access key ID"
create_secret "r2_secret_access_key" "Enter R2 secret access key"

echo "🎉 All secrets have been successfully updated!"
echo
echo "📋 Verify secrets were created:"
docker secret ls | grep -E "(elevenlabs_api_key|openai_api_key|api_key|storage_api_key|wp_auth_token|r2_access_key_id|r2_secret_access_key)"
echo
echo "✨ Ready to deploy with: docker stack deploy -c docker-compose.secure.yml lingoflow"