from app.core.config import get_settings
from app.integrations.comfyui import ComfyUIProvider
from app.integrations.ollama import OllamaProvider
from app.integrations.registry import registry


def register(client, email="ai@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "AI Tester", "email": email, "password": "secure-password-123"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_ai_provider_status_works_in_mock_mode(client):
    settings = get_settings()
    previous = settings.ai_mode
    settings.ai_mode = "mock"
    try:
        headers = register(client)
        response = client.get("/api/v1/ai/providers", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["health"]["mode"] == "mock"
        assert {provider["name"] for provider in data["providers"]} >= {
            "gemini",
            "groq",
            "cloudflare-workers-ai",
            "elevenlabs",
        }
    finally:
        settings.ai_mode = previous


def test_mock_gemini_text_generation(client):
    settings = get_settings()
    previous = settings.ai_mode
    settings.ai_mode = "mock"
    try:
        headers = register(client, "gemini@example.com")
        response = client.post(
            "/api/v1/ai/text/generate",
            headers=headers,
            json={"prompt": "Write a short creative script", "provider": "gemini"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["provider"] == "gemini"
        assert data["mock"] is True
        assert "[MOCK GEMINI RESPONSE]" in data["text"]
    finally:
        settings.ai_mode = previous


def test_mock_groq_transcription_and_asset_save(client):
    settings = get_settings()
    previous = settings.ai_mode
    settings.ai_mode = "mock"
    try:
        headers = register(client, "groq@example.com")
        response = client.post(
            "/api/v1/ai/transcription/create?save_as_asset=true",
            headers=headers,
            files={"file": ("sample.wav", b"RIFF" + b"\x00" * 28 + b"WAVE", "audio/wav")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["mock"] is True
        assert "[MOCK TRANSCRIPTION]" in data["text"]
        assert data["asset_id"]
    finally:
        settings.ai_mode = previous


def test_mock_cloudflare_image_saves_asset(client):
    settings = get_settings()
    previous = settings.ai_mode
    settings.ai_mode = "mock"
    try:
        headers = register(client, "cloudflare@example.com")
        response = client.post(
            "/api/v1/ai/images/generate",
            headers=headers,
            json={"prompt": "A luminous forest", "provider": "cloudflare", "width": 1024, "height": 1024},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["mock"] is True
        assert data["asset_id"]
    finally:
        settings.ai_mode = previous


def test_missing_gemini_key_returns_safe_error(client):
    settings = get_settings()
    previous_mode = settings.ai_mode
    previous_key = settings.gemini_api_key
    settings.ai_mode = "real"
    settings.gemini_api_key = ""
    try:
        headers = register(client, "missing-gemini@example.com")
        response = client.post(
            "/api/v1/ai/text/generate",
            headers=headers,
            json={"prompt": "Write a short script", "provider": "gemini"},
        )
        assert response.status_code == 503
        assert "Gemini API key" in response.json()["detail"]
    finally:
        settings.ai_mode = previous_mode
        settings.gemini_api_key = previous_key


def test_transcription_rejects_oversized_file(client):
    headers = register(client, "oversized@example.com")
    response = client.post(
        "/api/v1/ai/transcription/create",
        headers=headers,
        files={"file": ("large.mp3", b"x" * (25 * 1024 * 1024 + 1), "audio/mpeg")},
    )
    assert response.status_code == 413


def test_ollama_generates_text_using_local_api(monkeypatch):
    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "model": "llama3.2:3b",
                "message": {"content": "A locally generated answer."},
                "prompt_eval_count": 8,
                "eval_count": 12,
            }

    calls = {}

    def fake_post(url, **kwargs):
        calls["url"] = url
        calls["json"] = kwargs["json"]
        return FakeResponse()

    monkeypatch.setattr("app.integrations.ollama.httpx.post", fake_post)
    result = OllamaProvider().generate_text("Write something", system_prompt="Be creative")
    assert result["text"] == "A locally generated answer."
    assert result["mock"] is False
    assert calls["url"].endswith("/api/chat")
    assert calls["json"]["messages"][0]["role"] == "system"


def test_comfyui_uses_prompt_placeholder_and_saves_generated_image(tmp_path, monkeypatch):
    import json

    settings = get_settings()
    previous_url = settings.comfyui_base_url
    previous_path = settings.comfyui_workflow_path
    workflow_path = tmp_path / "workflow.json"
    workflow_path.write_text(json.dumps({
        "1": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}"}},
        "2": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512}},
    }), encoding="utf-8")
    settings.comfyui_base_url = "http://comfyui.test"
    settings.comfyui_workflow_path = str(workflow_path)

    class FakeResponse:
        def __init__(self, payload=None, content=b"", headers=None):
            self.status_code = 200
            self._payload = payload or {}
            self.content = content
            self.headers = headers or {}

        def json(self):
            return self._payload

        def raise_for_status(self):
            return None

    posted = {}

    def fake_post(url, **kwargs):
        posted.update(kwargs["json"])
        return FakeResponse({"prompt_id": "job-1"})

    def fake_get(url, **kwargs):
        if url.endswith("/history/job-1"):
            return FakeResponse({"job-1": {"outputs": {"3": {"images": [{"filename": "result.png"}]}}}})
        return FakeResponse(content=b"png-bytes", headers={"content-type": "image/png"})

    monkeypatch.setattr("app.integrations.comfyui.httpx.post", fake_post)
    monkeypatch.setattr("app.integrations.comfyui.httpx.get", fake_get)
    monkeypatch.setattr("app.integrations.comfyui.time.sleep", lambda _: None)
    try:
        result = ComfyUIProvider().generate_image("A night garden", 1024, 768)
        node = posted["prompt"]["1"]
        latent = posted["prompt"]["2"]["inputs"]
        assert node["inputs"]["text"] == "A night garden"
        assert latent == {"width": 1024, "height": 768}
        assert result["bytes"] == b"png-bytes"
        assert result["mock"] is False
    finally:
        settings.comfyui_base_url = previous_url
        settings.comfyui_workflow_path = previous_path


def test_local_transcription_route_saves_transcript_asset(client, monkeypatch):
    settings = get_settings()
    previous_mode = settings.ai_mode
    settings.ai_mode = "real"
    monkeypatch.setattr(
        registry.faster_whisper,
        "transcribe",
        lambda filename, content, language: {
            "text": "Transcribed locally.",
            "language": "en",
            "duration": 2.5,
            "segments": [{"start": 0.0, "end": 2.5, "text": "Transcribed locally."}],
            "model": "small",
            "mock": False,
        },
    )
    try:
        headers = register(client, "local-whisper@example.com")
        response = client.post(
            "/api/v1/ai/transcription/create?save_as_asset=true&provider=faster-whisper",
            headers=headers,
            files={"file": ("sample.wav", b"RIFF" + b"\x00" * 28 + b"WAVE", "audio/wav")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["provider"] == "faster-whisper"
        assert data["mock"] is False
        assert data["text"] == "Transcribed locally."
        assert data["asset_id"]
    finally:
        settings.ai_mode = previous_mode
