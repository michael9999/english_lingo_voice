import torch
import torchaudio
from io import BytesIO
from typing import Tuple


class VADService:
    """Silero VAD service for speech detection"""

    def __init__(self, sample_rate: int = 16000, threshold: float = 0.5):
        """
        Initialize Silero VAD service

        Args:
            sample_rate: Target sample rate for VAD (16000 Hz required by Silero)
            threshold: Speech detection threshold (0.0-1.0, default 0.5)
        """
        # Load Silero VAD model
        self.model, self.utils = torch.hub.load(
            repo_or_dir='snakers4/silero-vad',
            model='silero_vad',
            force_reload=False
        )
        self.sample_rate = sample_rate
        self.threshold = threshold

        # Extract utility functions
        (self.get_speech_timestamps,
         self.save_audio,
         self.read_audio,
         self.VADIterator,
         self.collect_chunks) = self.utils

    def convert_wav_to_tensor(self, wav_bytes: bytes) -> torch.Tensor:
        """
        Convert WAV audio bytes to 16kHz mono torch tensor

        Args:
            wav_bytes: Raw WAV audio bytes

        Returns:
            1D torch tensor at 16kHz sample rate
        """
        # Use torchaudio to load WAV (no FFmpeg needed for WAV)
        buffer = BytesIO(wav_bytes)
        waveform, orig_sample_rate = torchaudio.load(buffer)

        # Convert to mono if stereo
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)

        # Resample to 16kHz if needed (Silero requires 16kHz or 8kHz)
        if orig_sample_rate != self.sample_rate:
            resampler = torchaudio.transforms.Resample(
                orig_freq=orig_sample_rate,
                new_freq=self.sample_rate
            )
            waveform = resampler(waveform)

        # Return as 1D tensor
        return waveform.squeeze(0)

    def detect_speech_in_chunk(self, audio_chunk: bytes) -> Tuple[bool, float]:
        """
        Detect speech in a single audio chunk

        Args:
            audio_chunk: Raw audio bytes (WAV format)

        Returns:
            Tuple of (is_speech: bool, confidence: float)
            - is_speech: True if speech detected above threshold
            - confidence: Speech probability (0.0-1.0)
        """
        try:
            # Convert to tensor
            audio_tensor = self.convert_wav_to_tensor(audio_chunk)

            # Silero VAD requires exactly 512 samples for 16kHz (or 256 for 8kHz)
            window_size = 512 if self.sample_rate == 16000 else 256

            # If audio is shorter than window size, pad it
            if len(audio_tensor) < window_size:
                padding = window_size - len(audio_tensor)
                audio_tensor = torch.nn.functional.pad(audio_tensor, (0, padding))

            # Split audio into windows and get max speech probability
            max_speech_prob = 0.0
            for i in range(0, len(audio_tensor), window_size):
                window = audio_tensor[i:i + window_size]

                # Pad the last window if needed
                if len(window) < window_size:
                    padding = window_size - len(window)
                    window = torch.nn.functional.pad(window, (0, padding))

                # Get speech probability for this window
                speech_prob = self.model(window, self.sample_rate).item()
                max_speech_prob = max(max_speech_prob, speech_prob)

            # Threshold check
            is_speech = max_speech_prob > self.threshold

            return is_speech, max_speech_prob

        except Exception as e:
            print(f"[VAD Service] Error detecting speech: {e}")
            # On error, assume no speech to avoid false positives
            return False, 0.0

    def reset_states(self):
        """Reset VAD model states between utterances"""
        self.model.reset_states()
