from __future__ import annotations

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class GroqProvider:
    name = "groq"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        configured = bool(settings.groq_api_key)
        mock = settings.ai_mode.strip().lower() == "mock"
        return ProviderStatus(
            name=self.name,
            mode="mock" if mock else "real",
            configured=configured,
            available=configured or mock,
            capabilities=("audio_transcription", "speech_to_text", "text_processing"),
        )

    def transcribe(self, filename: str, content: bytes, language: str | None = None) -> dict:
        settings = get_settings()
        if settings.ai_mode.strip().lower() == "mock":
            return {
                "text": "[MOCK TRANSCRIPTION] This is sample transcription text, not audio-derived content.",
                "language": language or "en",
                "duration": None,
                "segments": [],
                "model": "mock",
                "mock": True,
            }
        if not settings.groq_api_key:
            raise ProviderUnavailableError(self.name, "Groq API key is not configured")
        try:
            from groq import Groq

            client = Groq(api_key=settings.groq_api_key)
            kwargs = {
                "file": (filename, content),
                "model": settings.groq_transcription_model,
                "response_format": "verbose_json",
            }
            if language:
                kwargs["language"] = language
            response = client.audio.transcriptions.create(**kwargs)
            data = response.model_dump() if hasattr(response, "model_dump") else vars(response)
            return {
                "text": getattr(response, "text", data.get("text", "")),
                "language": getattr(response, "language", language),
                "duration": getattr(response, "duration", data.get("duration")),
                "segments": getattr(response, "segments", data.get("segments", [])),
                "model": settings.groq_transcription_model,
                "mock": False,
            }
        except ProviderUnavailableError:
            raise
        except Exception as error:
            message = type(error).__name__
            status_code = 502
            if "413" in str(error) or "rate" in str(error).lower():
                status_code = 429
            raise ProviderUnavailableError(self.name, f"Groq transcription failed: {message}", status_code) from error
