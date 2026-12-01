import io
import os
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.app import main as main_module
from backend.app.database import Base, engine
from backend.app.main import app
from backend.app.providers import NormalizedJob


def setup_module():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def register(client: TestClient, email: str, password: str = "correct-horse-battery-staple"):
    return client.post("/api/v1/auth/sign-up", json={"email": email, "password": password})


def make_pdf_bytes(text: str = "Python FastAPI PostgreSQL") -> bytes:
    # Minimal valid PDF with a blank page; pypdf extracts empty or we can test both valid PDF header and mocked reader
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_auth_lifecycle_and_cors():
    client = TestClient(app)
    res = register(client, "authuser@example.com")
    assert res.status_code == 201
    assert res.json()["email"] == "authuser@example.com"

    # Duplicate email rejected
    dup = register(client, "authuser@example.com")
    assert dup.status_code == 409

    # Session persists on /me
    me = client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["email"] == "authuser@example.com"

    # Sign out clears session
    out = client.post("/api/v1/auth/sign-out")
    assert out.status_code == 204
    assert client.get("/api/v1/me").status_code == 401

    # Wrong password rejected
    bad = client.post(
        "/api/v1/auth/sign-in",
        json={"email": "authuser@example.com", "password": "wrong-password-long-enough"},
    )
    assert bad.status_code == 401

    # Valid sign-in restores session
    good = client.post(
        "/api/v1/auth/sign-in",
        json={"email": "authuser@example.com", "password": "correct-horse-battery-staple"},
    )
    assert good.status_code == 200
    assert client.get("/api/v1/me").status_code == 200

    # CORS preflight allows PUT for profile updates
    preflight = client.options(
        "/api/v1/profile",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PUT",
        },
    )
    assert preflight.status_code == 200
    assert "PUT" in preflight.headers.get("access-control-allow-methods", "")


def test_profile_and_fact_approval_and_deletion():
    client = TestClient(app)
    assert register(client, "profile@example.com").status_code == 201

    updated = client.put(
        "/api/v1/profile",
        json={
            "full_name": "Ada Lovelace",
            "headline": "Systems Engineer",
            "linkedin_url": "https://www.linkedin.com/in/ada",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Ada Lovelace"
    assert updated.json()["version"] == 2

    # Create draft fact
    fact = client.post(
        "/api/v1/profile/facts",
        json={"category": "skill", "value": "Python and FastAPI", "approved": False},
    )
    assert fact.status_code == 201
    fact_id = fact.json()["id"]
    assert fact.json()["approved"] is False

    # Approve and edit fact
    patched = client.patch(
        f"/api/v1/profile/facts/{fact_id}",
        json={"approved": True, "value": "Python, FastAPI, PostgreSQL"},
    )
    assert patched.status_code == 200
    assert patched.json()["approved"] is True
    assert patched.json()["value"] == "Python, FastAPI, PostgreSQL"

    # Unapprove
    unapproved = client.patch(f"/api/v1/profile/facts/{fact_id}", json={"approved": False})
    assert unapproved.status_code == 200
    assert unapproved.json()["approved"] is False

    # Delete / reject fact
    deleted = client.delete(f"/api/v1/profile/facts/{fact_id}")
    assert deleted.status_code == 204
    assert client.get("/api/v1/profile/facts").json() == []


def test_resume_upload_validation_and_completion():
    client = TestClient(app)
    assert register(client, "resume@example.com").status_code == 201

    # Invalid file extension
    bad_ext = client.post("/api/v1/profile/resume", json={"filename": "cv.docx", "size_bytes": 1024})
    assert bad_ext.status_code == 422

    # Oversized file (> 5 MB)
    too_big = client.post(
        "/api/v1/profile/resume",
        json={"filename": "cv.pdf", "size_bytes": 5 * 1024 * 1024 + 1},
    )
    assert too_big.status_code == 422

    with (
        patch.object(main_module, "signed_upload", return_value="https://minio.local/presigned-put"),
        patch.object(main_module, "signed_download", return_value="https://minio.local/presigned-get"),
    ):
        req = client.post("/api/v1/profile/resume", json={"filename": "resume.pdf", "size_bytes": 2048})
        assert req.status_code == 201
        resume_id = req.json()["resume_id"]
        assert req.json()["upload_url"] == "https://minio.local/presigned-put"

        # Invalid bytes rejected on completion
        with patch.object(main_module, "private_bytes", return_value=b"not-a-pdf"):
            bad_complete = client.post(f"/api/v1/profile/resume/{resume_id}/complete")
            assert bad_complete.status_code == 422

        # Valid PDF bytes parsed into draft fact
        pdf_bytes = make_pdf_bytes()
        with (
            patch.object(main_module, "private_bytes", return_value=pdf_bytes),
            patch.object(main_module, "PdfReader") as mock_reader,
        ):
            mock_page = type("Page", (), {"extract_text": lambda self: "Built FastAPI services in Python"})()
            mock_reader.return_value.pages = [mock_page]
            ok_complete = client.post(f"/api/v1/profile/resume/{resume_id}/complete")
            assert ok_complete.status_code == 200
            assert ok_complete.json()["status"] == "parsed"
            assert ok_complete.json()["draft_fact_created"] is True

        # List resumes and get signed download URL
        resumes = client.get("/api/v1/profile/resumes").json()
        assert len(resumes) == 1
        assert resumes[0]["status"] == "parsed"

        dl = client.get(f"/api/v1/profile/resume/{resume_id}/download")
        assert dl.status_code == 200
        assert dl.json()["download_url"] == "https://minio.local/presigned-get"

        # Extracted draft fact is unapproved by default
        facts = client.get("/api/v1/profile/facts").json()
        assert len(facts) == 1
        assert facts[0]["source"] == "resume"
        assert facts[0]["approved"] is False


def test_discovery_deduplication_matching_applications_and_agent_runs():
    user1 = TestClient(app)
    user2 = TestClient(app)
    assert register(user1, "cand1@example.com").status_code == 201
    assert register(user2, "cand2@example.com").status_code == 201

    sample_jobs = [
        NormalizedJob(
            provider="greenhouse",
            external_id="gh-101",
            title="Senior Python Backend Engineer",
            company="Acme Corp",
            source_url="https://boards.greenhouse.io/acme/jobs/101",
            description="We need Python, FastAPI, PostgreSQL, and distributed systems experience.",
            location="Remote",
            employment_type="Full-time",
            workplace_type="remote",
        ),
        NormalizedJob(
            provider="greenhouse",
            external_id="gh-102",
            title="Product Designer",
            company="Acme Corp",
            source_url="https://boards.greenhouse.io/acme/jobs/102",
            description="Figma, prototyping, user research, design systems.",
            location="Bengaluru",
            employment_type="Full-time",
            workplace_type="hybrid",
        ),
    ]

    class FakeProvider:
        async def fetch(self, board: str):
            return sample_jobs

    with patch.dict(main_module.PROVIDERS, {"greenhouse": FakeProvider()}):
        first_run = user1.post("/api/v1/jobs/discover", json={"provider": "greenhouse", "board": "acme"})
        assert first_run.status_code == 200
        assert first_run.json() == {"found": 2, "created": 2}

        # Second run deduplicates by provider + external_id
        second_run = user1.post("/api/v1/jobs/discover", json={"provider": "greenhouse", "board": "acme"})
        assert second_run.status_code == 200
        assert second_run.json() == {"found": 2, "created": 0}

    # Search, filter, save, unsave
    listed = user1.get("/api/v1/jobs?q=Python")
    assert listed.status_code == 200
    assert listed.headers["x-total-count"] == "1"
    python_job = listed.json()[0]
    assert python_job["company"] == "Acme Corp"
    assert python_job["location"] == "Remote"
    job_id = python_job["id"]

    assert user1.post(f"/api/v1/jobs/{job_id}/save").json()["saved"] is True
    assert len(user1.get("/api/v1/jobs?saved_only=true").json()) == 1
    assert user1.delete(f"/api/v1/jobs/{job_id}/save").json()["saved"] is False
    assert len(user1.get("/api/v1/jobs?saved_only=true").json()) == 0

    # Matching only uses approved facts
    user1.post(
        "/api/v1/profile/facts",
        json={"category": "skill", "value": "Python FastAPI PostgreSQL", "approved": False},
    )
    unapproved_match = user1.post(f"/api/v1/jobs/{job_id}/match").json()
    assert unapproved_match["evidence_fact_ids"] == []
    assert unapproved_match["score"] == 20

    # Approve fact -> score increases and evidence_facts populated
    fact_id = user1.get("/api/v1/profile/facts").json()[0]["id"]
    user1.patch(f"/api/v1/profile/facts/{fact_id}", json={"approved": True})
    approved_match = user1.post(f"/api/v1/jobs/{job_id}/match").json()
    assert approved_match["score"] > 20
    assert approved_match["evidence_fact_ids"] == [fact_id]
    assert len(approved_match["evidence_facts"]) == 1
    assert "preferred_coverage" in approved_match

    # Persisted match retrieval
    assert user1.get(f"/api/v1/jobs/{job_id}/match").status_code == 200
    assert len(user1.get("/api/v1/matches").json()) == 1

    # Applications: create, duplicate prevention, status update, event history, isolation
    app_res = user1.post("/api/v1/applications", json={"job_id": job_id, "notes": "Tailor backend bullet"})
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]
    assert app_res.json()["status"] == "Preparing"

    dup_app = user1.post("/api/v1/applications", json={"job_id": job_id})
    assert dup_app.status_code == 409

    bad_status = user1.patch(f"/api/v1/applications/{app_id}", json={"status": "AutoApplied"})
    assert bad_status.status_code == 422

    ok_status = user1.patch(f"/api/v1/applications/{app_id}", json={"status": "Awaiting Approval"})
    assert ok_status.status_code == 200
    assert ok_status.json()["status"] == "Awaiting Approval"

    events = user1.get(f"/api/v1/applications/{app_id}/events").json()
    assert len(events) == 2
    assert events[0]["event_type"] == "status_changed"
    assert events[0]["to_status"] == "Awaiting Approval"

    # User2 cannot access User1's application or agent runs
    assert user2.get("/api/v1/applications").json() == []
    assert user2.get(f"/api/v1/applications/{app_id}/events").status_code == 404
    assert user2.get("/api/v1/agent-runs").json() == []

    # Agent runs & retry
    runs = user1.get("/api/v1/agent-runs").json()
    assert len(runs) >= 3
    matching_run = next(r for r in runs if r["type"] == "matching")
    assert matching_run["retryable"] is True
    retry_res = user1.post(f"/api/v1/agent-runs/{matching_run['id']}/retry")
    assert retry_res.status_code == 200
    assert retry_res.json()["retried"] is True
