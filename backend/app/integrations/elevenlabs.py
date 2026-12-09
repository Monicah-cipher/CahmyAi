from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class ElevenLabsProvider:
    name = "elevenlabs"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        configured = bool(settings.elevenlabs_api_key)
        mock = settings.ai_mode.strip().lower() == "mock"
        return ProviderStatus(
            name=self.name,
            mode="mock" if mock else "real",
            configured=configured,
            available=configured or mock,
            capabilities=("text_to_speech", "voice_selection"),
        )

    def list_voices(self) -> list[dict]:
        settings = get_settings()
        if settings.ai_mode.strip().lower() == "mock":
            return [
                {"voice_id": "mock-rachel", "name": "Mock Rachel", "category": "development"},
                {"voice_id": "mock-drew", "name": "Mock Drew", "category": "development"},
            ]
        if not settings.elevenlabs_api_key:
            raise ProviderUnavailableError(self.name, "ElevenLabs API key is not configured")
        try:
            response = httpx.get(
                "https://api.elevenlabs.io/v1/voices",
                headers={"xi-api-key": settings.elevenlabs_api_key},
                timeout=30,
            )
            if response.status_code == 401:
                raise ProviderUnavailableError(self.name, "ElevenLabs credentials are invalid", 502)
            if response.status_code == 429:
                raise ProviderUnavailableError(self.name, "ElevenLabs usage limit reached", 429)
            response.raise_for_status()
            voices = response.json().get("voices", [])
            return [
                {
                    "voice_id": voice["voice_id"],
                    "name": voice.get("name", "Unnamed voice"),
                    "category": voice.get("category"),
                    "preview_url": voice.get("preview_url"),
                }
                for voice in voices
            ]
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError(self.name, f"ElevenLabs voice request failed: {type(error).__name__}", 502) from error

    def generate_speech(self, text: str, voice_id: str) -> dict:
        settings = get_settings()
        if settings.ai_mode.strip().lower() == "mock":
            from app.integrations.speech.local_espeak import LocalEspeakProvider
            content = LocalEspeakProvider().generate_speech(text, "en-us", 160)
            return {"bytes": content, "mime_type": "audio/wav", "model": "mock", "mock": True}
        if not settings.elevenlabs_api_key:
            raise ProviderUnavailableError(self.name, "ElevenLabs API key is not configured")
        try:
            response = httpx.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={
                    "xi-api-key": settings.elevenlabs_api_key,
                    "Accept": "audio/mpeg",
                    "Content-Type": "application/json",
                },
                json={
                    "text": text,
                    "model_id": settings.elevenlabs_model,
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
                },
                timeout=120,
            )
            if response.status_code == 401:
                raise ProviderUnavailableError(self.name, "ElevenLabs credentials are invalid", 502)
            if response.status_code == 429:
                raise ProviderUnavailableError(self.name, "ElevenLabs character or usage limit reached", 429)
            if response.status_code >= 400:
                raise ProviderUnavailableError(self.name, "ElevenLabs speech request failed", 502)
            return {
                "bytes": response.content,
                "mime_type": "audio/mpeg",
                "model": settings.elevenlabs_model,
                "mock": False,
            }
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError(self.name, f"ElevenLabs speech request failed: {type(error).__name__}", 502) from error
