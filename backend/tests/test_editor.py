def test_timeline_is_saved_and_restored(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Editor User",
            "email": "editor@example.com",
            "password": "secure-password-123",
        },
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Edit timeline"})
    assert project.status_code == 201
    project_id = project.json()["id"]

    saved = client.put(
        f"/api/v1/editor/projects/{project_id}",
        headers=headers,
        json={
            "aspect_ratio": "9:16",
            "tracks": [
                {
                    "track_type": "image",
                    "start_time": 1.5,
                    "duration": 4,
                    "position": 0,
                    "properties": {"transition": "cut"},
                }
            ],
        },
    )
    assert saved.status_code == 200
    restored = client.get(f"/api/v1/editor/projects/{project_id}", headers=headers)
    assert restored.status_code == 200
    assert restored.json()["aspect_ratio"] == "9:16"
    assert restored.json()["tracks"][0]["start_time"] == 1.5
