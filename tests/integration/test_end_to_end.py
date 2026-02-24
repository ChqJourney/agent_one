"""End-to-end integration tests."""
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


@pytest.fixture
def sample_word_doc():
    from tests.fixtures.sample_docs import create_sample_word
    return str(create_sample_word())


def test_health_check():
    """Test health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_list_skills():
    """Test skills listing."""
    response = client.get("/api/skills")
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data


def test_load_document_extractor_skill():
    """Test loading document extractor skill."""
    response = client.get("/api/skills/document_extractor")
    assert response.status_code == 200
    data = response.json()
    assert "sop" in data
    assert "document_extractor" in data["sop"]


def test_chat_stream_basic():
    """Test basic chat streaming."""
    response = client.post(
        "/api/chat/stream",
        json={"message": "Hello"}
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
