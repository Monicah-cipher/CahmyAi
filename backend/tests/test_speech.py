import shutil

import pytest


@pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="eSpeak NG is not installed")
def test_local_speech_saves_playable_wav(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Voice Tester",
            "email": "voice@example.com",
            "password": "secure-password-123",
        },
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    generated = client.post(
        "/api/v1/voice/generate",
        headers=headers,
        json={"text": "AURIXA local speech test", "voice": "en-us", "speed": 160},
    )
    assert generated.status_code == 201
    result = generated.json()
    assert result["provider"] == "local-espeak"
    audio = client.get(f"/api/v1/assets/{result['asset_id']}/download", headers=headers)
    assert audio.status_code == 200
    assert audio.content.startswith(b"RIFF") and audio.content[8:12] == b"WAVE"
    assert "not an AI voice" in result["notice"]
    client.delete(f"/api/v1/assets/{result['asset_id']}", headers=headers)
