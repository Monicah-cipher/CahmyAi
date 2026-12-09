from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class OllamaProvider:
    name = "ollama"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        available = False
        try:
            response = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.0)
            available = response.is_success and any(
                item.get("name") == settings.ollama_model
                or item.get("name", "").split(":")[0] == settings.ollama_model.split(":")[0]
                for item in response.json().get("models", [])
            )
        except (httpx.HTTPError, ValueError):
            pass
        return ProviderStatus(
            name=self.name,
            mode="local",
            configured=True,
            available=available,
            capabilities=("text", "prompt_enhancement", "creative_writing"),
        )

    def generate_text(self, prompt: str, system_prompt: str | None = None, temperature: float = 0.7) -> dict:
        settings = get_settings()
        try:
            response = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "messages": [
                        *([{"role": "system", "content": system_prompt}] if system_prompt else []),
                        {"role": "user", "content": prompt},
                    ],
                    "options": {"temperature": temperature},
                    "stream": False,
                },
                timeout=180,
            )
            if response.status_code == 404:
                raise ProviderUnavailableError(
                    self.name,
                    f"Ollama model '{settings.ollama_model}' is missing. Pull it with `ollama pull {settings.ollama_model}`.",
                )
            if response.status_code >= 400:
                raise ProviderUnavailableError(self.name, "Ollama text generation failed", 502)
            payload = response.json()
            return {
                "text": payload.get("message", {}).get("content", ""),
                "model": payload.get("model", settings.ollama_model),
                "mock": False,
                "usage": {
                    "prompt_tokens": payload.get("prompt_eval_count"),
                    "output_tokens": payload.get("eval_count"),
                },
            }
        except ProviderUnavailableError:
            raise
        except httpx.ConnectError as error:
            raise ProviderUnavailableError(self.name, "Ollama is not running or is unreachable") from error
        except httpx.TimeoutException as error:
            raise ProviderUnavailableError(self.name, "Ollama request timed out", 504) from error
        except (httpx.HTTPError, ValueError) as error:
            raise ProviderUnavailableError(self.name, "Ollama returned an invalid response", 502) from error
