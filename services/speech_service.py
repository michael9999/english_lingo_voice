import os
from typing import AsyncGenerator, Optional
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from openai import OpenAI
import asyncio
from io import BytesIO


class SpeechService:
    """Handle Text-to-Speech and Speech-to-Text operations"""

    def __init__(self, elevenlabs_api_key: Optional[str] = None, openai_api_key: Optional[str] = None, voice_id: Optional[str] = None):
        # Use provided parameters or fall back to environment variables
        self.elevenlabs_api_key = elevenlabs_api_key or os.getenv("ELEVENLABS_API_KEY")
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")

        if not self.elevenlabs_api_key:
            raise ValueError("ELEVENLABS_API_KEY not provided and environment variable not set")

        self.elevenlabs_client = ElevenLabs(api_key=self.elevenlabs_api_key)
        self.openai_client = OpenAI(api_key=self.openai_api_key) if self.openai_api_key else None

        # Default voice settings for natural speech
        self.voice_id = voice_id or os.getenv("ELEVENLABS_VOICE_ID", "EXAVITQu4vr4xnSDxMaL")  # Default: Sarah
        self.model_id = "eleven_turbo_v2_5"  # Fast, low-latency model

    async def text_to_speech_stream(
        self,
        text: str,
        voice_id: Optional[str] = None
    ) -> AsyncGenerator[bytes, None]:
        """
        Convert text to speech with streaming for real-time playback
        Yields audio chunks as they're generated
        """
        voice = voice_id or self.voice_id

        try:
            # Generate audio stream
            audio_stream = self.elevenlabs_client.text_to_speech.convert(
                text=text,
                voice_id=voice,
                model_id=self.model_id,
                output_format="mp3_44100_128",
                voice_settings=VoiceSettings(
                    stability=0.5,
                    similarity_boost=0.75,
                    style=0.0,
                    use_speaker_boost=True
                )
            )

            # Stream audio chunks
            for chunk in audio_stream:
                if chunk:
                    yield chunk
                    # Small delay to simulate real-time streaming
                    await asyncio.sleep(0.01)

        except Exception as e:
            print(f"Error in text_to_speech_stream: {e}")
            raise

    def _get_speed_settings(self, speaking_speed: str = "normal") -> dict:
        """Get voice settings based on speaking speed"""
        speed_configs = {
            "slow": {"stability": 0.7, "similarity_boost": 0.6, "style": 0.0},
            "normal": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0},
            "fast": {"stability": 0.3, "similarity_boost": 0.85, "style": 0.2}
        }
        return speed_configs.get(speaking_speed, speed_configs["normal"])

    async def text_to_speech(self, text: str, voice_id: Optional[str] = None, speaking_speed: str = "normal") -> bytes:
        """
        Convert text to speech and return complete audio
        
        Args:
            text: Text to convert to speech
            voice_id: Optional voice ID override
            speaking_speed: "slow", "normal", or "fast"
        """
        voice = voice_id or self.voice_id
        speed_settings = self._get_speed_settings(speaking_speed)

        try:
            audio = self.elevenlabs_client.text_to_speech.convert(
                text=text,
                voice_id=voice,
                model_id=self.model_id,
                output_format="mp3_44100_128",
                voice_settings=VoiceSettings(
                    stability=speed_settings["stability"],
                    similarity_boost=speed_settings["similarity_boost"],
                    style=speed_settings["style"],
                    use_speaker_boost=True
                )
            )

            # Collect all audio chunks
            audio_bytes = b""
            for chunk in audio:
                if chunk:
                    audio_bytes += chunk

            return audio_bytes

        except Exception as e:
            print(f"Error in text_to_speech: {e}")
            raise

    async def get_word_timings(self, text: str) -> list[dict]:
        """
        Get approximate word timings for real-time text display
        This is a simple approximation - ElevenLabs doesn't provide exact timings
        """
        words = text.split()
        # Approximate 150 words per minute average speaking rate
        avg_word_duration = 60 / 150  # ~0.4 seconds per word

        timings = []
        cumulative_time = 0.0

        for word in words:
            # Adjust duration based on word length
            word_duration = avg_word_duration * (len(word) / 5)
            timings.append({
                "word": word,
                "start": cumulative_time,
                "end": cumulative_time + word_duration
            })
            cumulative_time += word_duration

        return timings

    async def speech_to_text(self, audio_data: bytes) -> str:
        """
        Convert speech to text using OpenAI Whisper
        """
        if not self.openai_client:
            raise ValueError("OpenAI API key not set - required for speech-to-text")

        try:
            # Create a file-like object from bytes
            audio_file = BytesIO(audio_data)
            audio_file.name = "audio.webm"  # Required by OpenAI API

            # Transcribe audio
            transcript = self.openai_client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="en"
            )

            return transcript.text

        except Exception as e:
            print(f"Error in speech_to_text: {e}")
            raise

    async def get_available_voices(self) -> list[dict]:
        """
        Get list of available ElevenLabs voices
        """
        try:
            voices = self.elevenlabs_client.voices.get_all()
            return [
                {
                    "voice_id": voice.voice_id,
                    "name": voice.name,
                    "category": voice.category
                }
                for voice in voices.voices
            ]
        except Exception as e:
            print(f"Error getting voices: {e}")
            raise
