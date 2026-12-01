import os
from datetime import timedelta
from unittest.mock import MagicMock, patch

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from backend.app import main as main_module
from backend.app.config import settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import WorkflowRun
from backend.app.orchestration import check_daily_cap, recover_interrupted_workflows
from backend.app.providers import NormalizedJob
from backend.app.rate_limit import limiter
from backend.app.temporal_workflows import JobPipelineWorkflow, PipelineInput


def setup_module():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()


def register(client: TestClient, email: str):
    return client.post(
        "/api/v1/auth/sign-up",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )


def test_alembic_phase8_migration(tmp_path):
    db_file = tmp_path / "phase8_mig.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0002_phase7")
    command.upgrade(cfg, "head")
    assert db_file.exists()


def test_redis_rate_limiter_enforces_limit():
    fake_pipe = MagicMock()
    fake_pipe.execute.return_value = [11, True]
    fake_redis = MagicMock()
    fake_redis.pipeline.return_value = fake_pipe

    with (
        patch.object(settings(), "rate_limit_enabled", True),
        patch.object(limiter, "_get_redis", return_value=fake_redis),
    ):
        with pytest.raises(HTTPException) as exc:
            limiter.check("api:1.2.3.4", limit=10, window_seconds=60)
        assert exc.value.status_code == 429


def test_orchestration_pipeline_approval_cancellation_and_isolation():
    u1 = TestClient(app)
    u2 = TestClient(app)
    assert register(u1, "orch1@example.com").status_code == 201
    assert register(u2, "orch2@example.com").status_code == 201

    sample = [
        NormalizedJob(
            provider="greenhouse",
            external_id="gh-801",
            title="Staff Systems Engineer",
            company="Stripe",
            source_url="https://boards.greenhouse.io/stripe/jobs/801",
            description="Python, FastAPI, PostgreSQL, distributed systems.",
            location="Remote",
        )
    ]

    class FakeGH:
        async def fetch(self, board: str):
            return sample

    with patch.dict(main_module.PROVIDERS, {"greenhouse": FakeGH()}):
        assert u1.post("/api/v1/jobs/discover", json={"provider": "greenhouse", "board": "stripe"}).status_code == 200
    job_id = u1.get("/api/v1/jobs?provider=greenhouse").json()[0]["id"]

    # Approve a candidate fact
    u1.post(
        "/api/v1/profile/facts",
        json={"category": "skill", "value": "Python FastAPI PostgreSQL", "approved": True},
    )

    # Start workflow -> waits for human approval
    wf1 = u1.post(
        "/api/v1/workflows/job-pipeline",
        json={"job_id": job_id, "idempotency_key": "pipe-801"},
    )
    assert wf1.status_code == 201
    wf_data = wf1.json()
    assert wf_data["status"] == "waiting_for_approval"
    assert wf_data["current_stage"] == "approval_wait"
    assert len(wf_data["steps"]) == 3

    # Duplicate idempotency_key returns existing workflow without re-running
    wf_dup = u1.post(
        "/api/v1/workflows/job-pipeline",
        json={"job_id": job_id, "idempotency_key": "pipe-801"},
    )
    assert wf_dup.status_code == 201
    assert wf_dup.json()["id"] == wf_data["id"]

    # User 2 cannot view or cancel User 1's workflow or approvals
    assert u2.get(f"/api/v1/workflows/{wf_data['id']}").status_code == 404
    assert u2.post(f"/api/v1/workflows/{wf_data['id']}/cancel").status_code == 404
    assert u2.get("/api/v1/approvals").json() == []

    # Approve the pending request -> workflow completes
    approval_id = wf_data["result"]["approval_id"]
    dec = u1.post(
        f"/api/v1/approvals/{approval_id}/decision",
        json={"decision": "approved", "note": "Looks accurate"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"

    wf_after = u1.get(f"/api/v1/workflows/{wf_data['id']}").json()
    assert wf_after["status"] == "completed"

    # Cancellation invalidates pending approval
    wf2 = u1.post(
        "/api/v1/workflows/job-pipeline",
        json={"job_id": job_id, "idempotency_key": "pipe-802"},
    ).json()
    cancelled = u1.post(f"/api/v1/workflows/{wf2['id']}/cancel").json()
    assert cancelled["status"] == "cancelled"
    app2_id = wf2["result"]["approval_id"]
    approvals = {a["id"]: a for a in u1.get("/api/v1/approvals").json()}
    assert approvals[app2_id]["status"] == "invalidated"

    # Audit events recorded
    assert len(u1.get("/api/v1/audit-events").json()) >= 2


def test_target_companies_research_discovery_and_failed_provider():
    client = TestClient(app)
    assert register(client, "tc@example.com").status_code == 201

    tc = client.post(
        "/api/v1/companies",
        json={
            "name": "Linear",
            "website": "https://linear.app",
            "careers_url": "https://linear.app/careers",
            "ats_provider": "ashby",
            "ats_board": "linear",
            "priority": 1,
        },
    )
    assert tc.status_code == 201
    tc_id = tc.json()["id"]

    # Duplicate target company rejected
    assert client.post("/api/v1/companies", json={"name": "Linear"}).status_code == 409

    # Star & research
    assert client.post(f"/api/v1/companies/{tc_id}/star").json()["starred"] is True
    researched = client.post(f"/api/v1/companies/{tc_id}/research").json()
    assert len(researched["research_sources"]) == 3
    assert researched["researched_at"] is not None

    # Failed provider handling
    class FailingProvider:
        async def fetch(self, board: str):
            raise httpx.HTTPError("upstream 503")

    with patch.dict(main_module.PROVIDERS, {"ashby": FailingProvider()}):
        fail_res = client.post(f"/api/v1/companies/{tc_id}/discover")
        assert fail_res.status_code == 502


def test_restart_recovery_and_daily_caps():
    db = SessionLocal()
    try:
        wf = WorkflowRun(
            user_id="user-restart",
            workflow_type="job_application_pipeline",
            idempotency_key="restart-key-1",
            status="running",
            current_stage="resume_generation",
        )
        db.add(wf)
        db.commit()
        recovered = recover_interrupted_workflows(db)
        assert recovered >= 1
        db.refresh(wf)
        assert wf.status == "failed"
        assert "restart" in (wf.error_message or "").lower()

        with pytest.raises(HTTPException) as exc:
            check_daily_cap(db, "user-restart", "application_submit")
        assert exc.value.status_code == 403
    finally:
        db.close()


@pytest.mark.asyncio
async def test_temporal_workflow_approval_wait_and_signal():
    @activity.defn(name="qualification_and_matching_activity")
    async def mock_match(_data: PipelineInput) -> dict:
        return {"score": 88}

    @activity.defn(name="resume_generation_activity")
    async def mock_resume(_data: PipelineInput) -> str:
        return "art-123"

    @activity.defn(name="prepare_application_activity")
    async def mock_prep(_data: PipelineInput, _artifact_id: str) -> str:
        return "appr-456"

    async with await WorkflowEnvironment.start_time_skipping() as env, Worker(
        env.client,
        task_queue="test-queue",
        workflows=[JobPipelineWorkflow],
        activities=[mock_match, mock_resume, mock_prep],
    ):
        handle = await env.client.start_workflow(
            JobPipelineWorkflow.run,
            PipelineInput(user_id="u1", job_id="j1", workflow_run_id="wf1"),
            id="wf-test-1",
            task_queue="test-queue",
            execution_timeout=timedelta(minutes=5),
        )
        await env.sleep(1)
        stage = await handle.query(JobPipelineWorkflow.get_stage)
        assert stage == "approval_wait"

        await handle.signal(JobPipelineWorkflow.submit_approval, "approved")
        result = await handle.result()
        assert result["decision"] == "approved"
        assert result["score"] == 88
        assert result["artifact_id"] == "art-123"
