import importlib


def test_full_lifecycle_via_api(tmp_path, monkeypatch):
    monkeypatch.setenv("TOOLGAP_DATA_DIR", str(tmp_path / ".toolgap"))

    import toolgap_ai.api.app as app_module

    importlib.reload(app_module)

    from fastapi.testclient import TestClient

    client = TestClient(app_module.app)

    assert client.get("/health").json() == {"status": "ok"}

    tools = client.get("/tools").json()
    assert {t["name"] for t in tools} == {"calculator", "json_formatter"}

    ask_response = client.post(
        "/ask", json={"request": "How many days are between 2026-01-01 and 2026-01-17?"}
    )
    ask_data = ask_response.json()
    assert ask_data["status"] == "approval_required"
    proposal_id = ask_data["proposal_id"]

    approve_response = client.post(f"/proposals/{proposal_id}/approve")
    assert approve_response.json()["status"] == "completed"

    retry_response = client.post(f"/proposals/{proposal_id}/retry")
    retry_data = retry_response.json()
    assert retry_data["status"] == "completed"
    assert retry_data["data"] == 16

    tools_after = {t["name"] for t in client.get("/tools").json()}
    assert "date_difference" in tools_after
