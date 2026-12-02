import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from backend.app.ai import extract_job_requirements, resolve_task_route
from backend.app.config import settings
from backend.app.models import Job
from backend.app.providers import AdzunaProvider, JoobleProvider, ProviderError


@pytest.mark.asyncio
async def test_adzuna_pagination_currency_missing_creds_and_invalid_payload():
    prov = AdzunaProvider()
    assert prov.is_configured() is False
    with pytest.raises(ProviderError):
        await prov.fetch("python")

    async def fake_get_json(self, url, headers=None, params=None):
        if url.endswith("/search/1"):
            return {
                "results": [
                    {
                        "id": "adz-in-1",
                        "title": "Python Engineer",
                        "redirect_url": "https://adzuna.in/1",
                        "description": "FastAPI and PostgreSQL",
                        "company": {"display_name": "BengaluruTech"},
                        "location": {"display_name": "Bengaluru, India"},
                        "salary_min": 1800000,
                        "salary_max": 2500000,
                        "created": "2026-12-01T10:00:00Z",
                    }
                ]
            }
        return {
            "results": [
                {
                    "id": "adz-in-2",
                    "title": "Backend Engineer",
                    "redirect_url": "https://adzuna.in/2",
                    "description": "Python",
                    "company": {"display_name": "MumbaiTech"},
                    "location": {"display_name": "Mumbai, India"},
                    "created": "2026-12-01T09:00:00Z",
                }
            ]
        }

    with (
        patch.object(settings(), "adzuna_app_id", "test-id"),
        patch.object(settings(), "adzuna_app_key", "test-key"),
        patch.object(settings(), "adzuna_country", "in"),
        patch.object(settings(), "adzuna_max_pages", 2),
        patch.object(AdzunaProvider, "get_json", fake_get_json),
    ):
        assert prov.is_configured() is True
        jobs = await prov.fetch("python")
        assert len(jobs) == 2
        assert jobs[0].salary_currency == "INR"
        assert jobs[0].location_normalized == "Bengaluru, India"

    # Invalid payload raises ProviderError
    async def bad_get_json(self, url, headers=None, params=None):
        return ["not-a-dict"]

    with (
        patch.object(settings(), "adzuna_app_id", "test-id"),
        patch.object(settings(), "adzuna_app_key", "test-key"),
        patch.object(AdzunaProvider, "get_json", bad_get_json),
        pytest.raises(ProviderError),
    ):
        await prov.fetch("python")


@pytest.mark.asyncio
async def test_jooble_india_pagination_missing_creds_and_key_redaction():
    prov = JoobleProvider()
    assert prov.is_configured() is False
    with pytest.raises(ProviderError):
        await prov.fetch("react")

    captured_payloads = []

    async def fake_post_json(self, url, payload, headers=None):
        captured_payloads.append(payload)
        if payload["page"] == 1:
            return {
                "jobs": [
                    {
                        "id": "joo-1",
                        "title": "React Engineer",
                        "link": "https://jooble.org/j1",
                        "company": "PuneLabs",
                        "snippet": "TypeScript and React",
                        "location": "Pune, India",
                        "updated": "2 days ago",
                    }
                ]
            }
        return {"jobs": []}

    with (
        patch.object(settings(), "jooble_api_key", "secret-jooble-key"),
        patch.object(settings(), "jooble_location", "India"),
        patch.object(settings(), "jooble_max_pages", 2),
        patch.object(JoobleProvider, "post_json", fake_post_json),
    ):
        assert prov.is_configured() is True
        jobs = await prov.fetch("react")
        assert len(jobs) == 1
        assert captured_payloads[0]["location"] == "India"
        assert jobs[0].date_confidence == "inferred"


@pytest.mark.asyncio
async def test_gemini_default_and_groq_fallback():
    job = Job(
        provider="adzuna",
        external_id="g1",
        source_url="https://example.com/g1",
        title="Backend Engineer",
        description="Python, FastAPI, PostgreSQL",
    )
    valid_json = json.dumps(
        {
            "required_skills": ["python", "fastapi"],
            "preferred_skills": ["postgresql"],
            "experience_years": 2,
            "education_requirements": [],
            "responsibilities": [],
            "location_requirements": ["India"],
            "workplace_type": "remote",
            "employment_type": "Full-time",
            "seniority": "Mid",
            "mandatory_qualifications": [],
            "uncertainties": [],
        }
    )

    with (
        patch.object(settings(), "ai_provider", "gemini"),
        patch.object(settings(), "gemini_api_key", "gem-key"),
        patch.object(settings(), "groq_api_key", "groq-key"),
    ):
        p, _, m = resolve_task_route("extraction")
        assert p == "gemini"
        assert m == "gemini-flash-lite-latest"

        # Simulate Gemini failing -> automatic fallback to Groq
        fake_groq_resp = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=valid_json))],
            usage=SimpleNamespace(prompt_tokens=200, completion_tokens=80),
        )
        fake_oai_client = MagicMock()
        fake_oai_client.chat.completions.create = AsyncMock(return_value=fake_groq_resp)

        fake_httpx = MagicMock()
        fake_httpx.__aenter__ = AsyncMock(return_value=fake_httpx)
        fake_httpx.__aexit__ = AsyncMock(return_value=False)
        fake_httpx.post = AsyncMock(side_effect=RuntimeError("gemini 429"))

        with (
            patch("backend.app.ai.httpx.AsyncClient", return_value=fake_httpx),
            patch("backend.app.ai.AsyncOpenAI", return_value=fake_oai_client),
        ):
            extracted, used_model = await extract_job_requirements(job)
            assert used_model == "openai/gpt-oss-20b"
            assert extracted.source_mode == "groq:openai/gpt-oss-20b"
            assert "python" in extracted.required_skills
