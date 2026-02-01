import os
from functools import lru_cache
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Environment
    environment: str = "development"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # API Security
    api_key: str = ""  # Required in production

    # CORS - comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    # ElevenLabs
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "EXAVITQu4vr4xnSDxMaL"  # Default: Sarah voice

    # OpenAI
    openai_api_key: str = ""

    # Storage API
    storage_api_url: str = "http://localhost:8001/api/store"
    storage_api_key: str = ""

    # VAD Configuration
    min_silence_duration: float = 0.450
    max_silence_duration: float = 0.800
    min_speech_duration: float = 0.300

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string"""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def validate_production_settings(self) -> None:
        """Validate that required settings are present in production"""
        if self.is_production:
            missing = []
            if not self.api_key:
                missing.append("API_KEY")
            if not self.elevenlabs_api_key:
                missing.append("ELEVENLABS_API_KEY")
            if not self.openai_api_key:
                missing.append("OPENAI_API_KEY")

            if missing:
                raise ValueError(f"Missing required environment variables for production: {', '.join(missing)}")


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    settings = Settings()
    settings.validate_production_settings()
    return settings
