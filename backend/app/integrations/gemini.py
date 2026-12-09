from __future__ import annotations

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class GeminiProvider:
    name = "gemini"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        configured = bool(settings.gemini_api_key)
        mock = settings.ai_mode.strip().lower() == "mock"
        return ProviderStatus(
            name=self.name,
            mode="mock" if mock else "real",
            configured=configured,
            available=configured or mock,
            capabilities=("text", "prompt_enhancement", "creative_writing"),
        )

    def generate_text(self, prompt: str, system_prompt: str | None = None, temperature: float = 0.7) -> dict:
        settings = get_settings()
        if settings.ai_mode.strip().lower() == "mock":
            return {
                "text": f"[MOCK GEMINI RESPONSE] {prompt.strip()}",
                "model": "mock",
                "mock": True,
                "usage": {},
            }
        if not settings.gemini_api_key:
            raise ProviderUnavailableError(self.name, "Gemini API key is not configured")
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                ),
            )
            usage = getattr(response, "usage_metadata", None)
            usage_data = {}
            if usage is not None:
                usage_data = {
                    "prompt_tokens": getattr(usage, "prompt_token_count", None),
                    "output_tokens": getattr(usage, "candidates_token_count", None),
                    "total_tokens": getattr(usage, "total_token_count", None),
                }
            return {
                "text": response.text or "",
                "model": settings.gemini_model,
                "mock": False,
                "usage": usage_data,
            }
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError(self.name, f"Gemini request failed: {type(error).__name__}", 502) from error
