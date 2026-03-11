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
        import wave
        import struct
        
        # Parse WAV bytes directly without torchaudio
        buffer = BytesIO(wav_bytes)
        try:
            with wave.open(buffer, 'rb') as wav_file:
                n_channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()
                orig_sample_rate = wav_file.getframerate()
                n_frames = wav_file.getnframes()
                raw_data = wav_file.readframes(n_frames)
        except Exception as e:
            # If wave parsing fails, try reading as raw PCM (16-bit, 16kHz)
            raw_data = wav_bytes[44:] if len(wav_bytes) > 44 else wav_bytes
            n_channels = 1
            sample_width = 2
            orig_sample_rate = 16000
        
        # Convert raw bytes to numpy array
        if sample_width == 2:
            samples = struct.unpack(f'<{len(raw_data)//2}h', raw_data)
        else:
            samples = struct.unpack(f'<{len(raw_data)}b', raw_data)
        
        # Convert to float tensor normalized to [-1, 1]
        waveform = torch.tensor(samples, dtype=torch.float32) / 32768.0
        
        # Convert to mono if stereo
        if n_channels > 1:
            waveform = waveform.reshape(-1, n_channels).mean(dim=1)

        # Resample to 16kHz if needed (Silero requires 16kHz or 8kHz)
        if orig_sample_rate != self.sample_rate:
            print(f"[VAD Service] Resampling from {orig_sample_rate}Hz to {self.sample_rate}Hz, samples: {len(waveform)}")
            resampler = torchaudio.transforms.Resample(
                orig_freq=orig_sample_rate,
                new_freq=self.sample_rate
            )
            waveform = resampler(waveform.unsqueeze(0)).squeeze(0)
            print(f"[VAD Service] After resample: {len(waveform)} samples")

        return waveform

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
