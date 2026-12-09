import base64
import shutil

import pytest


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/lWQAAAAASUVORK5CYII="
)


def register(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Studio User", "email": email, "password": "secure-password-123"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_asset_upload_is_private_and_deletable(client):
    owner_headers = register(client, "asset-owner@example.com")
    other_headers = register(client, "asset-other@example.com")
    upload = client.post(
        "/api/v1/assets/upload",
        headers=owner_headers,
        files={"file": ("sample.png", PNG, "image/png")},
    )
    assert upload.status_code == 201
    asset_id = upload.json()["id"]
    assert client.get(f"/api/v1/assets/{asset_id}", headers=other_headers).status_code == 404
    downloaded = client.get(f"/api/v1/assets/{asset_id}/download", headers=owner_headers)
    assert downloaded.status_code == 200
    assert downloaded.content == PNG
    preview = client.get(f"/api/v1/assets/{asset_id}/preview", headers=owner_headers)
    assert preview.status_code == 200
    assert preview.content == PNG
    assert preview.headers["content-disposition"].startswith("inline;")
    assert client.get(f"/api/v1/assets/{asset_id}/preview", headers=other_headers).status_code == 404
    assert client.patch(
        f"/api/v1/assets/{asset_id}",
        headers=owner_headers,
        json={"original_filename": "  renamed.png  "},
    ).json()["original_filename"] == "renamed.png"
    assert client.get(f"/api/v1/assets/{asset_id}", headers=other_headers).status_code == 404
    assert client.patch(
        f"/api/v1/assets/{asset_id}",
        headers=other_headers,
        json={"original_filename": "not-yours.png"},
    ).status_code == 404
    assert client.patch(
        f"/api/v1/assets/{asset_id}",
        headers=owner_headers,
        json={"original_filename": "  "},
    ).status_code == 422
    assert client.patch(
        f"/api/v1/assets/{asset_id}",
        headers=owner_headers,
        json={"original_filename": None},
    ).status_code == 422
    assert client.delete(f"/api/v1/assets/{asset_id}", headers=owner_headers).status_code == 204


def test_local_image_demo_is_explicit_and_saved(client):
    headers = register(client, "image-demo@example.com")
    generated = client.post(
        "/api/v1/images/generate",
        headers=headers,
        json={"prompt": "A calm purple garden", "aspect_ratio": "1:1"},
    )
    assert generated.status_code == 201
    result = generated.json()
    assert result["provider"] == "local-demo"
    assert "not AI-generated" in result["demo_notice"]
    job = client.get(f"/api/v1/jobs/{result['job_id']}", headers=headers)
    assert job.status_code == 200
    assert job.json()["status"] == "completed"
    asset = client.get(f"/api/v1/assets/{result['asset_id']}", headers=headers)
    assert asset.status_code == 200
    assert asset.json()["asset_metadata"]["demo"] is True
    client.delete(f"/api/v1/assets/{result['asset_id']}", headers=headers)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="FFmpeg is not installed")
def test_ffmpeg_renders_playable_still_video(client):
    headers = register(client, "video-demo@example.com")
    uploaded = client.post(
        "/api/v1/assets/upload",
        headers=headers,
        files={"file": ("sample.png", PNG, "image/png")},
    )
    assert uploaded.status_code == 201
    response = client.post(
        "/api/v1/video/image-to-video",
        headers=headers,
        json={"image_asset_id": uploaded.json()["id"], "duration_seconds": 2},
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["provider"] == "ffmpeg-still-animation"
    assert "not AI-generated" in result["notice"]
    video_asset = client.get(f"/api/v1/assets/{result['asset_id']}", headers=headers)
    assert video_asset.status_code == 200
    assert video_asset.json()["mime_type"] == "video/mp4"
    content = client.get(f"/api/v1/assets/{result['asset_id']}/download", headers=headers).content
    assert content[4:8] == b"ftyp"
    client.delete(f"/api/v1/assets/{result['asset_id']}", headers=headers)
    client.delete(f"/api/v1/assets/{uploaded.json()['id']}", headers=headers)
