def test_workflow_definition_validation_and_execution(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Workflow User",
            "email": "workflow@example.com",
            "password": "secure-password-123",
        },
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    invalid = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={
            "name": "Invalid dependency",
            "workflow_definition": {
                "steps": [
                    {"id": "second", "type": "image_demo", "input": {"prompt": "A demo"}, "depends_on": ["first"]}
                ]
            },
        },
    )
    assert invalid.status_code == 422

    created = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={
            "name": "Create a demo illustration",
            "workflow_definition": {
                "steps": [{"id": "poster", "type": "image_demo", "input": {"prompt": "Purple mountain poster"}}]
            },
        },
    )
    assert created.status_code == 201
    workflow_id = created.json()["id"]
    run = client.post(f"/api/v1/workflows/{workflow_id}/execute", headers=headers)
    assert run.status_code == 201
    assert run.json()["status"] == "completed"
    assert len(run.json()["result"]["asset_ids"]) == 1
    history = client.get(f"/api/v1/workflows/{workflow_id}/runs", headers=headers)
    assert history.status_code == 200 and len(history.json()) == 1
    for asset_id in run.json()["result"]["asset_ids"]:
        client.delete(f"/api/v1/assets/{asset_id}", headers=headers)
