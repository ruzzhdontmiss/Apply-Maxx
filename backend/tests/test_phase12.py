import os
from datetime import UTC, datetime, timedelta

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from backend.app.database import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import Company, Job


def setup_module():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def register(client: TestClient, email: str):
    return client.post(
        "/api/v1/auth/sign-up",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )


def seed_jobs() -> tuple[str, str]:
    db = SessionLocal()
    try:
        comp = Company(name="Acme AI", website="https://acme.example.com")
        db.add(comp)
        db.flush()

        now = datetime.now(UTC)
        job_match = Job(
            provider="greenhouse",
            external_id="gh-phase12-1",
            company_id=comp.id,
            title="Senior Python FastAPI Engineer",
            location="Remote",
            location_normalized="Remote",
            work_mode="remote",
            employment_type="full-time",
            description="We need Python, FastAPI, PostgreSQL, and Docker.",
            source_url="https://boards.greenhouse.io/acme/jobs/1",
            apply_url="https://boards.greenhouse.io/acme/jobs/1#apply",
            posted_at=now - timedelta(days=1),
            date_confidence="provider_reported",
            date_source="test",
            is_active=True,
        )
        job_other = Job(
            provider="lever",
            external_id="lv-phase12-2",
            company_id=comp.id,
            title="Staff Rust Kernel Engineer",
            location="Bengaluru",
            location_normalized="Bengaluru",
            work_mode="onsite",
            employment_type="full-time",
            description="Requires Rust, eBPF, and Linux Kernel.",
            source_url="https://jobs.lever.co/acme/2",
            apply_url="https://jobs.lever.co/acme/2/apply",
            posted_at=now - timedelta(days=2),
            date_confidence="provider_reported",
            date_source="test",
            is_active=True,
        )
        db.add_all([job_match, job_other])
        db.commit()
        return job_match.id, job_other.id
    finally:
        db.close()


def test_alembic_phase12_migration(tmp_path):
    db_file = tmp_path / "phase12_mig.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0005_phase11a")
    command.upgrade(cfg, "head")

    mig_engine = create_engine(f"sqlite:///{db_file}")
    insp = inspect(mig_engine)
    tables = set(insp.get_table_names())
    assert {"dismissed_jobs", "saved_searches", "cover_letters"}.issubset(tables)
    app_cols = {c["name"] for c in insp.get_columns("applications")}
    assert {"next_action", "follow_up_at", "submitted_at"}.issubset(app_cols)
    mig_engine.dispose()


def test_dismiss_curated_saved_search_cover_letter_and_analytics():
    job_match_id, job_other_id = seed_jobs()
    client = TestClient(app)
    res = register(client, "phase12-user@example.com")
    assert res.status_code == 201

    # Add approved and unapproved facts
    client.put(
        "/api/v1/profile",
        json={"full_name": "Rohan Verma", "headline": "Backend Engineer"},
    )
    approved_fact = client.post(
        "/api/v1/profile/facts",
        json={
            "category": "skill",
            "value": "Python, FastAPI, PostgreSQL",
            "source": "user_provided",
        },
    ).json()
    client.patch(f"/api/v1/profile/facts/{approved_fact['id']}", json={"approved": True})

    unapproved_fact = client.post(
        "/api/v1/profile/facts",
        json={
            "category": "skill",
            "value": "SecretUnapprovedQuantumSkill",
            "source": "user_provided",
        },
    ).json()
    assert unapproved_fact["approved"] is False

    # 1. Curated shortlist ranks Python/FastAPI job above Rust job
    curated = client.get("/api/v1/curated?limit=10")
    assert curated.status_code == 200
    curated_items = curated.json()
    assert len(curated_items) >= 2
    assert curated_items[0]["job_id"] == job_match_id
    assert curated_items[0]["score"] > curated_items[1]["score"]

    # 2. Dismiss job -> excluded from GET /api/v1/jobs and /curated, included with exclude_dismissed=false
    dismiss_res = client.post(f"/api/v1/jobs/{job_other_id}/dismiss")
    assert dismiss_res.status_code in (200, 201)
    assert dismiss_res.json()["dismissed"] is True

    jobs_default = client.get("/api/v1/jobs?freshness=all").json()
    assert all(item["id"] != job_other_id for item in jobs_default)

    jobs_with_dismissed = client.get("/api/v1/jobs?freshness=all&exclude_dismissed=false").json()
    assert any(item["id"] == job_other_id for item in jobs_with_dismissed)

    curated_after = client.get("/api/v1/curated?limit=10").json()
    assert all(item["job_id"] != job_other_id for item in curated_after)

    # Undismiss works
    undismiss = client.delete(f"/api/v1/jobs/{job_other_id}/dismiss")
    assert undismiss.status_code == 200
    assert undismiss.json()["dismissed"] is False

    # Dismiss again to verify analytics dismissed_jobs_count
    client.post(f"/api/v1/jobs/{job_other_id}/dismiss")
    client.post(f"/api/v1/jobs/{job_match_id}/save")

    # 3. Saved searches CRUD + user isolation
    ss_res = client.post(
        "/api/v1/saved-searches",
        json={
            "name": "Remote Python",
            "query": {"q": "Python", "work_mode": "remote", "freshness": "7d"},
            "alert_enabled": True,
        },
    )
    assert ss_res.status_code == 201
    ss_id = ss_res.json()["id"]
    assert len(client.get("/api/v1/saved-searches").json()) == 1

    other_client = TestClient(app)
    register(other_client, "phase12-other@example.com")
    assert other_client.get("/api/v1/saved-searches").json() == []
    assert other_client.delete(f"/api/v1/saved-searches/{ss_id}").status_code == 404

    assert client.delete(f"/api/v1/saved-searches/{ss_id}").status_code == 204
    assert client.get("/api/v1/saved-searches").json() == []

    # 4. Cover letter generation grounded strictly in approved facts
    cl_res = client.post(f"/api/v1/jobs/{job_match_id}/cover-letter")
    assert cl_res.status_code == 201
    cl = cl_res.json()
    assert approved_fact["id"] in cl["source_fact_ids"]
    assert unapproved_fact["id"] not in cl["source_fact_ids"]
    assert "SecretUnapprovedQuantumSkill" not in cl["content_markdown"]
    assert "Python" in cl["content_markdown"]
    assert cl["approved"] is False

    cl_patch = client.patch(
        f"/api/v1/cover-letters/{cl['id']}",
        json={"content_markdown": cl["content_markdown"] + "\n\nEdited.", "approved": True},
    )
    assert cl_patch.status_code == 200
    assert cl_patch.json()["approved"] is True
    assert "Edited." in cl_patch.json()["content_markdown"]
    assert len(client.get("/api/v1/cover-letters").json()) == 1

    # 5. Expanded application statuses + submitted_at + next_action + follow_up_at
    app_res = client.post("/api/v1/applications", json={"job_id": job_match_id})
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]
    assert app_res.json()["apply_url"] == "https://boards.greenhouse.io/acme/jobs/1#apply"

    follow_up = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    patch_res = client.patch(
        f"/api/v1/applications/{app_id}",
        json={
            "status": "Applied",
            "next_action": "Follow up with hiring manager",
            "follow_up_at": follow_up,
        },
    )
    assert patch_res.status_code == 200
    patched_app = patch_res.json()
    assert patched_app["status"] == "Applied"
    assert patched_app["submitted_at"] is not None
    assert patched_app["next_action"] == "Follow up with hiring manager"
    assert patched_app["follow_up_at"] is not None

    interview_res = client.patch(
        f"/api/v1/applications/{app_id}",
        json={"status": "Interview"},
    )
    assert interview_res.status_code == 200
    assert interview_res.json()["status"] == "Interview"

    # 6. Overview analytics returns real persisted counts
    analytics = client.get("/api/v1/analytics/overview")
    assert analytics.status_code == 200
    data = analytics.json()
    assert data["total_jobs_discovered"] >= 2
    assert data["new_jobs_7d"] >= 2
    assert data["saved_jobs_count"] == 1
    assert data["dismissed_jobs_count"] == 1
    assert data["applications_prepared"] == 1
    assert data["applications_submitted"] == 1
    assert data["interviews_count"] == 1
    assert data["offers_count"] == 0
    assert data["pipeline_breakdown"].get("Interview") == 1
    assert len(data["upcoming_follow_ups"]) == 1
