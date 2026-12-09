from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


@lru_cache(maxsize=2)
def load_model(model_size: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel

    return WhisperModel(model_size, device=device, compute_type=compute_type)


class FasterWhisperProvider:
    name = "faster-whisper"

    def status(self) -> ProviderStatus:
        try:
            import faster_whisper  # noqa: F401
            available = True
        except ImportError:
            available = False
        return ProviderStatus(
            name=self.name,
            mode="local",
            configured=True,
            available=available,
            capabilities=("audio_transcription", "speech_to_text"),
        )

    def transcribe(self, filename: str, content: bytes, language: str | None = None) -> dict:
        try:
            from faster_whisper import WhisperModel  # noqa: F401
        except ImportError as error:
            raise ProviderUnavailableError(
                self.name,
                "Local transcription is not installed. Install backend/requirements-local-ai.txt.",
            ) from error

        import os
        import tempfile

        settings = get_settings()
        path = None
        try:
            suffix = os.path.splitext(filename)[1] or ".audio"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as audio_file:
                audio_file.write(content)
                path = audio_file.name
            model = load_model(
                settings.faster_whisper_model,
                settings.faster_whisper_device,
                settings.faster_whisper_compute_type,
            )
            segments, info = model.transcribe(path, language=language, vad_filter=True)
            transcript_segments = [
                {"start": segment.start, "end": segment.end, "text": segment.text.strip()}
                for segment in segments
            ]
            return {
                "text": " ".join(segment["text"] for segment in transcript_segments).strip(),
                "language": info.language,
                "duration": info.duration,
                "segments": transcript_segments,
                "model": settings.faster_whisper_model,
                "mock": False,
            }
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError(
                self.name,
                f"Local transcription failed: {type(error).__name__}",
                422,
            ) from error
        finally:
            if path and os.path.exists(path):
                os.unlink(path)
