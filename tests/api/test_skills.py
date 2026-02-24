from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_list_skills_empty():
    response = client.get("/api/skills")
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data


def test_get_skill_not_found():
    response = client.get("/api/skills/nonexistent")
    assert response.status_code == 200
