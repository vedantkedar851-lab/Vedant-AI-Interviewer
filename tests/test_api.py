import uuid

from fastapi.testclient import TestClient
from app.main import app
from app.services.avatar_service import AvatarService
from app.services.question_service import QuestionService

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_session():
    created = client.post(
        "/api/v1/sessions",
        json={"name": "Alex Morgan", "target_role": "Backend Developer"},
    )
    assert created.status_code == 200
    session_id = created.json()["id"]
    fetched = client.get(f"/api/v1/sessions/{session_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Alex Morgan"
    assert client.delete(f"/api/v1/sessions/{session_id}").status_code == 200


def test_invalid_interview_mode():
    created = client.post(
        "/api/v1/sessions",
        json={"name": "Taylor Smith", "target_role": "Data Analyst"},
    )
    session_id = created.json()["id"]
    response = client.post(
        f"/api/v1/sessions/{session_id}/interview/start",
        json={"mode": "audio"},
    )
    assert response.status_code == 400


def test_signup_login_and_wrong_password():
    email = f"{uuid.uuid4()}@example.com"
    signup = client.post(
        "/api/v1/auth/signup",
        json={"name": "Auth Tester", "email": email, "password": "securepass123"},
    )
    assert signup.status_code == 200
    assert signup.json()["redirect"] == "/dashboard"
    duplicate = client.post(
        "/api/v1/auth/signup",
        json={"name": "Auth Tester", "email": email, "password": "securepass123"},
    )
    assert duplicate.status_code == 409
    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrongpassword"},
    )
    assert wrong.status_code == 401
    correct = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    assert correct.status_code == 200


def test_video_interview_starts_with_avatar_fallback(monkeypatch):
    async def create_avatar_session(self):
        return {"configured": False, "fallback": "text", "message": "Avatar provider is unavailable."}

    monkeypatch.setattr(AvatarService, "create_session", create_avatar_session)
    monkeypatch.setattr(
        QuestionService,
        "generate_questions",
        lambda self, target_role, profile: [
            {"question": f"Question {index} for {target_role}", "category": "Technical"}
            for index in range(6)
        ],
    )
    created = client.post(
        "/api/v1/sessions",
        json={"name": "Video Mode Tester", "target_role": "Frontend Developer"},
    )
    session_id = created.json()["id"]
    started = client.post(
        f"/api/v1/sessions/{session_id}/interview/start",
        json={"mode": "video"},
    )
    assert started.status_code == 200
    assert started.json()["mode"] == "video"
    assert started.json()["question_count"] == 6
    assert started.json()["avatar"]["fallback"] == "text"
    assert client.delete(f"/api/v1/sessions/{session_id}").status_code == 200
