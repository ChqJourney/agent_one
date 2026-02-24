from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_chat_stream_endpoint():
    response = client.post(
        "/api/chat/stream",
        json={"message": "Hello"}
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
