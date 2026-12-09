from __future__ import annotations

import base64

import httpx

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class CloudflareImageProvider:
    name = "cloudflare-workers-ai"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        configured = bool(settings.cloudflare_account_id and settings.cloudflare_api_token)
        mock = settings.ai_mode.strip().lower() == "mock"
        return ProviderStatus(
            name=self.name,
            mode="mock" if mock else "real",
            configured=configured,
            available=configured or mock,
            capabilities=("text_to_image", "image_prompt_processing"),
        )

    def generate_image(self, prompt: str, width: int = 1024, height: int = 1024) -> dict:
        settings = get_settings()
        if settings.ai_mode.strip().lower() == "mock":
            from app.integrations.images.demo import DemoImageProvider
            ratio = "1:1"
            if width * 9 == height * 16:
                ratio = "16:9"
            elif width * 16 == height * 9:
                ratio = "9:16"
            content = DemoImageProvider().generate_svg(prompt, ratio)
            return {"bytes": content, "mime_type": "image/svg+xml", "model": "mock", "mock": True}
        if not settings.cloudflare_account_id or not settings.cloudflare_api_token:
            raise ProviderUnavailableError(self.name, "Cloudflare account ID or API token is not configured")
        url = f"https://api.cloudflare.com/client/v4/accounts/{settings.cloudflare_account_id}/ai/run/{settings.cloudflare_image_model}"
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"},
                json={"prompt": prompt},
                timeout=120,
            )
            if response.status_code >= 400:
                detail = "Cloudflare request failed"
                if response.status_code == 429:
                    raise ProviderUnavailableError(self.name, "Cloudflare usage limit reached", 429)
                raise ProviderUnavailableError(self.name, detail, 502)
            content_type = response.headers.get("content-type", "")
            if "image/" in content_type:
                return {"bytes": response.content, "mime_type": content_type.split(";")[0], "model": settings.cloudflare_image_model, "mock": False}
            payload = response.json()
            result = payload.get("result", payload)
            encoded = result.get("image") or result.get("b64_json")
            if not encoded:
                raise ProviderUnavailableError(self.name, "Cloudflare returned no image data", 502)
            return {
                "bytes": base64.b64decode(encoded),
                "mime_type": "image/png",
                "model": settings.cloudflare_image_model,
                "mock": False,
            }
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError(self.name, f"Cloudflare image request failed: {type(error).__name__}", 502) from error
