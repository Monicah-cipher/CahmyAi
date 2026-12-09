def register(client, email="alex@example.com"):
    return client.post(
        "/api/v1/auth/register",
        json={"full_name": "Alex Kim", "email": email, "password": "secure-password-123"},
    )


def test_registration_login_and_refresh_rotation(client):
    registration = register(client)
    assert registration.status_code == 201
    data = registration.json()
    assert data["user"]["full_name"] == "Alex Kim"
    assert client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}
    ).status_code == 200

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "ALEX@example.com", "password": "secure-password-123"},
    )
    assert login.status_code == 200

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["refresh_token"] != data["refresh_token"]
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]}).status_code == 401


def test_projects_are_isolated_by_owner(client):
    owner = register(client).json()
    other = register(client, "other@example.com").json()
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    created = client.post("/api/v1/projects", json={"name": "Campaign"}, headers=owner_headers)
    assert created.status_code == 201
    project_id = created.json()["id"]
    assert client.get(f"/api/v1/projects/{project_id}", headers=other_headers).status_code == 404
    assert client.get("/api/v1/projects", headers=other_headers).json() == []
