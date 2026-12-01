import os

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app


def setup_module(): Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
def register(client, email): return client.post("/api/v1/auth/sign-up", json={"email": email, "password": "correct-horse-battery-staple"})
def test_profile_and_facts_are_isolated():
    first, second = TestClient(app), TestClient(app)
    assert register(first, "first@example.com").status_code == 201
    assert register(second, "second@example.com").status_code == 201
    fact = first.post("/api/v1/profile/facts", json={"category": "skill", "value": "Python", "approved": True})
    assert fact.status_code == 201
    assert len(first.get("/api/v1/profile/facts").json()) == 1
    assert second.get("/api/v1/profile/facts").json() == []
    assert second.patch(f"/api/v1/profile/facts/{fact.json()['id']}", json={"category":"skill", "value":"Nope", "approved":False}).status_code == 404
def test_protected_routes_require_session(): assert TestClient(app).get("/api/v1/profile").status_code == 401
