from fastapi.testclient import TestClient
from main import app
from api.execute import pending_confirmations

client = TestClient(app)


def test_confirm_execution_not_found():
    response = client.post(
        "/api/execute/confirm",
        json={
            "confirmation_id": "nonexistent",
            "approved": True
        }
    )
    assert response.status_code == 404


def test_get_pending_none():
    response = client.get("/api/execute/pending/test-session")
    assert response.status_code == 200
    assert response.json()["status"] == "none"
