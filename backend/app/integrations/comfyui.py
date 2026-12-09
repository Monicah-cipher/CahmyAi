from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.integrations.ai_base import ProviderStatus, ProviderUnavailableError


class ComfyUIProvider:
    name = "comfyui"

    def status(self) -> ProviderStatus:
        settings = get_settings()
        workflow_configured = bool(settings.comfyui_workflow_path) and Path(settings.comfyui_workflow_path).is_file()
        available = False
        if workflow_configured:
            try:
                response = httpx.get(f"{settings.comfyui_base_url.rstrip('/')}/system_stats", timeout=1.0)
                available = response.is_success
            except httpx.HTTPError:
                pass
        return ProviderStatus(
            name=self.name,
            mode="local",
            configured=workflow_configured,
            available=available,
            capabilities=("text_to_image",),
        )

    def generate_image(self, prompt: str, width: int, height: int) -> dict:
        settings = get_settings()
        workflow_path = Path(settings.comfyui_workflow_path) if settings.comfyui_workflow_path else None
        if workflow_path is None or not workflow_path.is_file():
            raise ProviderUnavailableError(
                self.name,
                "ComfyUI is not configured. Set COMFYUI_WORKFLOW_PATH to an API-format workflow JSON file.",
            )
        try:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ProviderUnavailableError(self.name, "ComfyUI workflow configuration is invalid") from error
        if not isinstance(workflow, dict) or not workflow:
            raise ProviderUnavailableError(self.name, "ComfyUI workflow must be a non-empty API-format JSON object")

        prompt_nodes = 0
        for node in workflow.values():
            inputs = node.get("inputs", {}) if isinstance(node, dict) else {}
            for key, value in list(inputs.items()):
                if isinstance(value, str) and "{{prompt}}" in value:
                    inputs[key] = value.replace("{{prompt}}", prompt)
                    prompt_nodes += 1
            if isinstance(node, dict) and node.get("class_type") == "EmptyLatentImage":
                inputs["width"] = width
                inputs["height"] = height
        if not prompt_nodes:
            raise ProviderUnavailableError(
                self.name,
                "ComfyUI workflow needs a text input containing the {{prompt}} placeholder.",
            )

        base_url = settings.comfyui_base_url.rstrip("/")
        client_id = str(uuid.uuid4())
        try:
            queued = httpx.post(
                f"{base_url}/prompt",
                json={"prompt": workflow, "client_id": client_id},
                timeout=30,
            )
            if queued.status_code >= 400:
                raise ProviderUnavailableError(self.name, "ComfyUI rejected the configured workflow", 422)
            prompt_id = queued.json().get("prompt_id")
            if not prompt_id:
                raise ProviderUnavailableError(self.name, "ComfyUI returned no prompt ID", 502)

            deadline = time.monotonic() + 300
            while time.monotonic() < deadline:
                history = httpx.get(f"{base_url}/history/{prompt_id}", timeout=15)
                history.raise_for_status()
                prompt_history = history.json().get(prompt_id, {})
                outputs = prompt_history.get("outputs", {})
                for output in outputs.values():
                    images = output.get("images", [])
                    if not images:
                        continue
                    image = images[0]
                    response = httpx.get(
                        f"{base_url}/view",
                        params={
                            "filename": image["filename"],
                            "subfolder": image.get("subfolder", ""),
                            "type": image.get("type", "output"),
                        },
                        timeout=30,
                    )
                    response.raise_for_status()
                    mime_type = response.headers.get("content-type", "image/png").split(";")[0]
                    if mime_type not in {"image/png", "image/jpeg", "image/webp"}:
                        raise ProviderUnavailableError(self.name, "ComfyUI returned an unsupported image format", 502)
                    return {
                        "bytes": response.content,
                        "mime_type": mime_type,
                        "model": "configured-comfyui-workflow",
                        "mock": False,
                    }
                time.sleep(1)
            raise ProviderUnavailableError(self.name, "ComfyUI image generation timed out", 504)
        except ProviderUnavailableError:
            raise
        except httpx.ConnectError as error:
            raise ProviderUnavailableError(self.name, "ComfyUI is not running or is unreachable") from error
        except httpx.TimeoutException as error:
            raise ProviderUnavailableError(self.name, "ComfyUI request timed out", 504) from error
        except (httpx.HTTPError, ValueError, KeyError) as error:
            raise ProviderUnavailableError(self.name, "ComfyUI returned an invalid response", 502) from error
