import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from backend.app.ai import (
    LLMCallResult,
    build_outreach_draft,
    build_tailored_resume_markdown,
    check_llm_budget,
    estimate_cost_usd,
    extract_job_requirements,
    record_llm_usage,
    resolve_task_route,
)
from backend.app.config import settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.matching import deterministic_match
from backend.app.models import CandidateFact, CandidateProfile, Job


def setup_module():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def register(client: TestClient, email: str):
    return client.post(
        "/api/v1/auth/sign-up",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )


def test_alembic_phase11a_migration(tmp_path):
    db_file = tmp_path / "phase11a_mig.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0004_phase10")
    command.upgrade(cfg, "head")
    assert db_file.exists()


def test_deepseek_default_and_per_task_routing():
    cfg = settings()
    assert cfg.ai_provider == "gemini"
    assert cfg.ai_model == "gemini-flash-lite-latest"
    assert cfg.deepseek_base_url == "https://api.deepseek.com"

    with (
        patch.object(cfg, "ai_provider", "deepseek"),
        patch.object(cfg, "ai_model", "deepseek-flash"),
        patch.object(cfg, "deepseek_api_key", "ds-test-key"),
        patch.object(cfg, "anthropic_api_key", "ant-test-key"),
        patch.object(cfg, "ai_route_reasoning", "anthropic:claude-3-5-haiku-latest"),
    ):
        p_ext, _, m_ext = resolve_task_route("extraction")
        assert p_ext == "deepseek"
        assert m_ext == "deepseek-flash"

        p_rea, _, m_rea = resolve_task_route("reasoning")
        assert p_rea == "anthropic"
        assert m_rea == "claude-3-5-haiku-latest"


@pytest.mark.asyncio
async def test_all_four_llm_providers_mocked_and_fallback():
    job = Job(
        provider="greenhouse",
        external_id="eval-1",
        source_url="https://example.com/1",
        title="Senior Python Backend Engineer",
        location="Remote",
        description="Requires Python, FastAPI, PostgreSQL, and 4+ years of experience. Docker preferred.",
    )
    sample_json = json.dumps(
        {
            "required_skills": ["python", "fastapi", "postgresql"],
            "preferred_skills": ["docker"],
            "experience_years": 4,
            "education_requirements": [],
            "responsibilities": ["Build APIs"],
            "location_requirements": ["Remote"],
            "workplace_type": "remote",
            "employment_type": "Full-time",
            "seniority": "Senior",
            "mandatory_qualifications": ["4+ years Python"],
            "uncertainties": [],
        }
    )

    # 1. DeepSeek & OpenAI via AsyncOpenAI mock
    fake_oai_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=sample_json))],
        usage=SimpleNamespace(prompt_tokens=400, completion_tokens=120),
    )
    fake_oai_client = MagicMock()
    fake_oai_client.chat.completions.create = AsyncMock(return_value=fake_oai_resp)

    for prov, model in [("deepseek", "deepseek-flash"), ("openai", "gpt-4o-mini")]:
        with (
            patch.object(settings(), "ai_provider", prov),
            patch.object(settings(), "ai_model", model),
            patch.object(settings(), "deepseek_api_key", "ds-key"),
            patch.object(settings(), "openai_api_key", "oai-key"),
            patch("backend.app.ai.AsyncOpenAI", return_value=fake_oai_client),
        ):
            extracted, used_model = await extract_job_requirements(job)
            assert used_model == model
            assert "python" in extracted.required_skills
            assert extracted.experience_years == 4

    # 2. Anthropic via AsyncAnthropic mock
    fake_ant_msg = SimpleNamespace(
        content=[SimpleNamespace(text=sample_json)],
        usage=SimpleNamespace(input_tokens=400, output_tokens=120),
    )
    fake_ant_client = MagicMock()
    fake_ant_client.messages.create = AsyncMock(return_value=fake_ant_msg)
    with (
        patch.object(settings(), "ai_provider", "anthropic"),
        patch.object(settings(), "ai_model", "claude-3-5-haiku-latest"),
        patch.object(settings(), "anthropic_api_key", "ant-key"),
        patch("backend.app.ai.AsyncAnthropic", return_value=fake_ant_client),
    ):
        extracted, used_model = await extract_job_requirements(job)
        assert used_model == "claude-3-5-haiku-latest"
        assert "fastapi" in extracted.required_skills

    # 3. Gemini via httpx mock
    fake_gem_resp = MagicMock()
    fake_gem_resp.raise_for_status = MagicMock()
    fake_gem_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": sample_json}]}}],
        "usageMetadata": {"promptTokenCount": 400, "candidatesTokenCount": 120},
    }
    fake_httpx = MagicMock()
    fake_httpx.__aenter__ = AsyncMock(return_value=fake_httpx)
    fake_httpx.__aexit__ = AsyncMock(return_value=False)
    fake_httpx.post = AsyncMock(return_value=fake_gem_resp)
    with (
        patch.object(settings(), "ai_provider", "gemini"),
        patch.object(settings(), "ai_model", "gemini-2.0-flash"),
        patch.object(settings(), "gemini_api_key", "gem-key"),
        patch("backend.app.ai.httpx.AsyncClient", return_value=fake_httpx),
    ):
        extracted, used_model = await extract_job_requirements(job)
        assert used_model == "gemini-2.0-flash"
        assert "postgresql" in extracted.required_skills

    # 4. Invalid JSON / error -> deterministic fallback
    bad_oai_client = MagicMock()
    bad_oai_client.chat.completions.create = AsyncMock(side_effect=RuntimeError("network down"))
    with (
        patch.object(settings(), "ai_provider", "deepseek"),
        patch.object(settings(), "deepseek_api_key", "ds-key"),
        patch("backend.app.ai.AsyncOpenAI", return_value=bad_oai_client),
    ):
        extracted, used_model = await extract_job_requirements(job)
        assert used_model == "deterministic-fallback"
        assert "python" in extracted.required_skills


@pytest.mark.asyncio
async def test_budget_enforcement_and_usage_endpoints():
    client = TestClient(app)
    assert register(client, "budget@example.com").status_code == 201
    user_id = client.get("/api/v1/me").json()["id"]

    db = SessionLocal()
    try:
        # Record usage exceeding daily budget
        record_llm_usage(
            db,
            user_id=user_id,
            workflow_id=None,
            task_type="extraction",
            provider="deepseek",
            model="deepseek-flash",
            input_tokens=5_000_000,
            output_tokens=2_500_000,
            latency_ms=120,
        )
        db.commit()
        assert check_llm_budget(db, user_id) is False

        job = Job(
            provider="greenhouse",
            external_id="b-1",
            source_url="https://example.com/b1",
            title="Python Engineer",
            description="Python and SQL",
        )
        with patch.object(settings(), "deepseek_api_key", "ds-secret-key"):
            _, mode = await extract_job_requirements(job, db=db, user_id=user_id)
            assert mode == "deterministic-budget-fallback"
    finally:
        db.close()

    # Status & usage endpoints never expose secret keys
    status_res = client.get("/api/v1/llm/status").json()
    assert status_res["provider"] == "gemini"
    assert status_res["daily_spend_usd"] > 0
    assert "ds-secret-key" not in json.dumps(status_res)

    usage_res = client.get("/api/v1/llm/usage").json()
    assert len(usage_res) >= 1
    assert usage_res[0]["provider"] == "deepseek"

    with (
        patch.object(settings(), "deepseek_api_key", "ds-secret-key"),
        patch(
            "backend.app.phase8_routes.call_llm_json",
            new=AsyncMock(
                return_value=LLMCallResult(
                    text='{"ok": true}',
                    provider="deepseek",
                    model="deepseek-flash",
                    input_tokens=10,
                    output_tokens=5,
                    estimated_cost_usd=0.000002,
                    latency_ms=45,
                )
            ),
        ),
    ):
        hc = client.post("/api/v1/llm/health-check").json()
        assert hc["available"] is True
        assert hc["provider"] == "deepseek"


@pytest.mark.asyncio
async def test_evaluation_suite_grounding_and_cost_comparison():
    fixtures = [
        Job(
            provider="greenhouse",
            external_id="ev-be",
            source_url="https://example.com/be",
            title="Backend Engineer",
            description="Python, FastAPI, PostgreSQL, Docker required. 3+ years experience.",
        ),
        Job(
            provider="lever",
            external_id="ev-fe",
            source_url="https://example.com/fe",
            title="Frontend Engineer",
            description="TypeScript, React, Figma required.",
        ),
    ]
    profile = CandidateProfile(user_id="u-eval", full_name="Ada Lovelace", headline="Backend Engineer")
    facts = [
        CandidateFact(id="f1", profile_id="p1", category="skill", value="Python, FastAPI, PostgreSQL", approved=True),
        CandidateFact(id="f2", profile_id="p1", category="skill", value="Kubernetes and Rust", approved=False),
    ]

    for job in fixtures:
        extracted, _ = await extract_job_requirements(job)
        match = deterministic_match(job, facts, extracted=extracted)
        # Unapproved fact f2 must NEVER appear in evidence
        assert "f2" not in match["evidence_fact_ids"]
        md, _ = build_tailored_resume_markdown(profile, [f for f in facts if f.approved], job, match["missing_terms"])
        assert "Kubernetes and Rust" not in md
        assert "Python, FastAPI, PostgreSQL" in md

        subj, body = build_outreach_draft("recruiter", "Alex", "Recruiter", "Acme", profile, [facts[0]], job)
        assert "Acme" in subj and "Python, FastAPI, PostgreSQL" in body

    # Cost comparison on identical 1,000 input / 300 output tokens
    ds_cost = estimate_cost_usd("deepseek-flash", 1000, 300)
    oai_cost = estimate_cost_usd("gpt-4o-mini", 1000, 300)
    ant_cost = estimate_cost_usd("claude-3-5-haiku-latest", 1000, 300)
    assert ds_cost < oai_cost < ant_cost
