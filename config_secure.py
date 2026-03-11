"""
Secure configuration module for LingoFlow Voice API.
Reads secrets from Docker secrets and environment variables.
"""
import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional


def read_secret(secret_name: str) -> Optional[str]:
    """
    Read secret from Docker secrets mount point.
    Falls back to environment variable for development.
    """
    secret_path = Path(f"/run/secrets/{secret_name}")

    if secret_path.exists():
        try:
            return secret_path.read_text().strip()
        except Exception as e:
            print(f"Warning: Could not read secret {secret_name}: {e}")
            return None

    # Fallback to environment variable (for development)
    env_var = secret_name.upper()
    return os.getenv(env_var)


class SecureSettings(BaseSettings):
    """Secure application settings using Docker secrets."""

    # Non-secret configuration (can be in environment)
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=False, env="DEBUG")
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")
    cors_origins: str = Field(default="http://localhost:3000", env="CORS_ORIGINS")
    elevenlabs_voice_id: str = Field(default="EXAVITQu4vr4xnSDxMaL", env="ELEVENLABS_VOICE_ID")
    storage_api_url: str = Field(default="", env="STORAGE_API_URL")
    min_silence_duration: float = Field(default=0.450, env="MIN_SILENCE_DURATION")
    max_silence_duration: float = Field(default=0.800, env="MAX_SILENCE_DURATION")
    min_speech_duration: float = Field(default=0.300, env="MIN_SPEECH_DURATION")

    # Secrets (read from Docker secrets)
    elevenlabs_api_key: Optional[str] = Field(default=None)
    openai_api_key: Optional[str] = Field(default=None)
    api_key: Optional[str] = Field(default=None)
    storage_api_key: Optional[str] = Field(default=None)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Load secrets from Docker secrets mount
        self.elevenlabs_api_key = read_secret("elevenlabs_api_key")
        self.openai_api_key = read_secret("openai_api_key")
        self.api_key = read_secret("api_key")
        self.storage_api_key = read_secret("storage_api_key")

        # Validate required secrets
        self._validate_secrets()

    def _validate_secrets(self):
        """Validate that required secrets are present."""
        required_secrets = {
            "elevenlabs_api_key": self.elevenlabs_api_key,
            "openai_api_key": self.openai_api_key,
            "api_key": self.api_key
        }

        missing_secrets = [name for name, value in required_secrets.items() if not value]

        if missing_secrets and self.environment == "production":
            raise ValueError(f"Missing required secrets: {', '.join(missing_secrets)}")

        if missing_secrets:
            print(f"Warning: Missing secrets (using fallback): {', '.join(missing_secrets)}")

    @property
    def cors_origins_list(self) -> list[str]:
        """Convert CORS origins string to list."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.environment.lower() == "production"

    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
def get_secure_settings() -> SecureSettings:
    """Get secure settings instance."""
    return SecureSettings()


# Example usage in your main application
if __name__ == "__main__":
    settings = get_secure_settings()

    print("=== Configuration Status ===")
    print(f"Environment: {settings.environment}")
    print(f"Host: {settings.host}:{settings.port}")
    print(f"CORS Origins: {settings.cors_origins_list}")

    print("\n=== Secrets Status ===")
    secrets_status = {
        "ElevenLabs API Key": "✓ Loaded" if settings.elevenlabs_api_key else "✗ Missing",
        "OpenAI API Key": "✓ Loaded" if settings.openai_api_key else "✗ Missing",
        "API Key": "✓ Loaded" if settings.api_key else "✗ Missing",
        "Storage API Key": "✓ Loaded" if settings.storage_api_key else "✗ Missing"
    }

    for secret_name, status in secrets_status.items():
        print(f"{secret_name}: {status}")