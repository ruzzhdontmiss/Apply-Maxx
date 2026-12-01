import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_apply_maxx.db"
os.environ["AUTH_SECRET"] = "test-secret"

from backend.app import main as main_module
from backend.app.config import settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import Company, Job
from backend.app.providers import (
    AdzunaProvider,
    ArbeitnowProvider,
    AshbyProvider,
    GreenhouseProvider,
    JoobleProvider,
    LeverProvider,
    NormalizedJob,
    RemoteOKProvider,
    RemotiveProvider,
    USAJobsProvider,
    finalize_normalized_job,
    parse_relative_date,
)


def setup_module():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def register(client: TestClient, email: str):
    return client.post(
        "/api/v1/auth/sign-up",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )


def test_alembic_phase10_migration(tmp_path):
    db_file = tmp_path / "phase10_mig.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0003_phase8")
    command.upgrade(cfg, "head")
    assert db_file.exists()


@pytest.mark.asyncio
async def test_all_provider_adapters_normalize_fixtures():
    now_iso = datetime.now(UTC).isoformat()

    async def fake_get_json(self, url, headers=None, params=None):
        if "greenhouse" in url:
            return {"jobs": [{"id": 1, "title": "GH Eng", "absolute_url": "https://gh/1", "content": "Python", "location": {"name": "Remote"}, "updated_at": now_iso}]}
        if "lever" in url:
            return [{"id": "lv1", "text": "Lever Eng", "hostedUrl": "https://lv/1", "descriptionPlain": "React", "categories": {"location": "NYC"}, "createdAt": int(datetime.now(UTC).timestamp() * 1000)}]
        if "ashby" in url:
            return {"jobs": [{"id": "ash1", "title": "Ashby Eng", "jobUrl": "https://ash/1", "descriptionPlain": "FastAPI", "location": "Remote", "publishedAt": now_iso}]}
        if "remotive" in url:
            return {"jobs": [{"id": 99, "title": "Remotive Eng", "company_name": "RemCo", "url": "https://rem/99", "description": "Python", "publication_date": now_iso}]}
        if "remoteok" in url:
            return [{"legal": "notice"}, {"id": 77, "position": "RemoteOK Eng", "company": "ROK", "url": "https://rok/77", "description": "SQL", "date": now_iso, "salary_min": 120000, "salary_max": 160000}]
        if "arbeitnow" in url:
            return {"data": [{"slug": "arb-1", "title": "Arbeit Eng", "company_name": "ArbCo", "url": "https://arb/1", "description": "Docker", "remote": True, "created_at": int(datetime.now(UTC).timestamp())}]}
        if "adzuna" in url:
            return {"results": [{"id": "adz1", "title": "Adzuna Eng", "redirect_url": "https://adz/1", "description": "AWS", "company": {"display_name": "AdzCo"}, "location": {"display_name": "US"}, "created": now_iso}]}
        if "usajobs" in url:
            return {"SearchResult": {"SearchResultItems": [{"MatchedObjectDescriptor": {"PositionID": "usa1", "PositionTitle": "Gov Eng", "PositionURI": "https://usa/1", "OrganizationName": "OMB", "PublicationStartDate": now_iso}}]}}
        return {}

    async def fake_post_json(self, url, payload, headers=None):
        return {"jobs": [{"id": "joo1", "title": "Jooble Eng", "link": "https://joo/1", "company": "JooCo", "snippet": "Go", "updated": "2 days ago"}]}

    with (
        patch.object(GreenhouseProvider, "get_json", fake_get_json),
        patch.object(LeverProvider, "get_json", fake_get_json),
        patch.object(AshbyProvider, "get_json", fake_get_json),
        patch.object(RemotiveProvider, "get_json", fake_get_json),
        patch.object(RemoteOKProvider, "get_json", fake_get_json),
        patch.object(ArbeitnowProvider, "get_json", fake_get_json),
        patch.object(AdzunaProvider, "get_json", fake_get_json),
        patch.object(USAJobsProvider, "get_json", fake_get_json),
        patch.object(JoobleProvider, "post_json", fake_post_json),
        patch.object(settings(), "adzuna_app_id", "id"),
        patch.object(settings(), "adzuna_app_key", "key"),
        patch.object(settings(), "jooble_api_key", "key"),
        patch.object(settings(), "usajobs_api_key", "key"),
        patch.object(settings(), "usajobs_user_agent", "test@example.com"),
    ):
        for prov, arg in [
            (GreenhouseProvider(), "acme"),
            (LeverProvider(), "acme"),
            (AshbyProvider(), "acme"),
            (RemotiveProvider(), ""),
            (RemoteOKProvider(), ""),
            (ArbeitnowProvider(), ""),
            (AdzunaProvider(), "python"),
            (JoobleProvider(), "go"),
            (USAJobsProvider(), "software"),
        ]:
            jobs = await prov.fetch(arg)
            assert len(jobs) == 1
            assert jobs[0].provider == prov.name
            assert jobs[0].posted_at is not None

    rel_dt, rel_conf = parse_relative_date("3 days ago")
    assert rel_dt is not None and rel_conf == "inferred"


def test_freshness_filters_dedup_sources_and_llm_status():
    client = TestClient(app)
    assert register(client, "p10@example.com").status_code == 201

    # Sources registry lists awaiting_authorization portals honestly and blocks discover
    sources = client.get("/api/v1/sources").json()
    by_id = {s["provider"]: s for s in sources}
    assert by_id["remotive"]["auth_status"] == "public_api"
    assert by_id["linkedin"]["auth_status"] == "awaiting_authorization"
    assert by_id["naukri"]["auth_status"] == "awaiting_authorization"
    assert client.post("/api/v1/jobs/discover", json={"provider": "naukri", "board": ""}).status_code == 403

    # LLM status never exposes secrets
    llm = client.get("/api/v1/llm/status").json()
    assert llm["configured"] is False
    assert llm["fallback_mode"] == "deterministic-extractor-v1"

    # Seed jobs with distinct posted_at ages (2 days ago, 10 days ago, and unknown/None)
    db = SessionLocal()
    try:
        comp = Company(name="FreshCo")
        db.add(comp)
        db.flush()
        now = datetime.now(UTC)
        j_recent = Job(
            provider="remotive",
            external_id="r-recent",
            company_id=comp.id,
            title="Recent Engineer",
            source_url="https://example.com/recent",
            apply_url="https://example.com/recent",
            description="Python remote",
            work_mode="remote",
            posted_at=now - timedelta(days=2),
            first_seen_at=now,
            last_seen_at=now,
            date_confidence="provider_reported",
        )
        j_old = Job(
            provider="remotive",
            external_id="r-old",
            company_id=comp.id,
            title="Old Engineer",
            source_url="https://example.com/old",
            apply_url="https://example.com/old",
            description="Python remote",
            work_mode="remote",
            posted_at=now - timedelta(days=10),
            first_seen_at=now,  # first_seen_at is TODAY, must NOT satisfy 7d freshness!
            last_seen_at=now,
            date_confidence="provider_reported",
        )
        j_unknown = Job(
            provider="remotive",
            external_id="r-unknown",
            company_id=comp.id,
            title="Unknown Date Engineer",
            source_url="https://example.com/unknown",
            apply_url="https://example.com/unknown",
            description="Python onsite",
            work_mode="onsite",
            posted_at=None,
            first_seen_at=now,
            last_seen_at=now,
            date_confidence="unknown",
        )
        db.add_all([j_recent, j_old, j_unknown])
        db.commit()
    finally:
        db.close()

    # 7d freshness must return ONLY j_recent (not j_old even though first_seen_at is today, and not j_unknown)
    res_7d = client.get("/api/v1/jobs?freshness=7d&provider=remotive").json()
    titles_7d = {j["title"] for j in res_7d}
    assert "Recent Engineer" in titles_7d
    assert "Old Engineer" not in titles_7d
    assert "Unknown Date Engineer" not in titles_7d

    # unknown freshness returns j_unknown
    res_unk = client.get("/api/v1/jobs?freshness=unknown&provider=remotive").json()
    assert any(j["title"] == "Unknown Date Engineer" for j in res_unk)

    # work_mode filter
    res_onsite = client.get("/api/v1/jobs?freshness=all&work_mode=onsite&provider=remotive").json()
    assert all(j["work_mode"] == "onsite" for j in res_onsite)

    # 3-tier deduplication: fingerprint dedup prevents duplicate even with different external_id
    item1 = finalize_normalized_job(
        NormalizedJob(
            provider="arbeitnow",
            external_id="arb-dup-1",
            title="Platform Engineer",
            company="DedupCo",
            source_url="https://dedup.example/1",
            description="Build distributed systems in Python.",
            location="Berlin",
            posted_at=datetime.now(UTC),
            date_confidence="provider_reported",
        )
    )
    item2_same_fp = finalize_normalized_job(
        NormalizedJob(
            provider="arbeitnow",
            external_id="arb-dup-2",
            title="Platform Engineer",
            company="DedupCo",
            source_url="https://dedup.example/2",
            description="Build distributed systems in Python.",
            location="Berlin",
            posted_at=datetime.now(UTC),
            date_confidence="provider_reported",
        )
    )

    class DedupProv:
        def is_configured(self):
            return True

        async def fetch(self, board=""):
            return [item1, item2_same_fp]

    with patch.dict(main_module.PROVIDERS, {"arbeitnow": DedupProv()}):
        d_res = client.post("/api/v1/jobs/discover", json={"provider": "arbeitnow", "board": ""}).json()
        assert d_res == {"found": 2, "created": 1}


def test_scheduled_discovery_failure_isolation_and_idempotency():
    client = TestClient(app)
    assert register(client, "sched@example.com").status_code == 201

    class GoodProv:
        def is_configured(self):
            return True

        async def fetch(self, board=""):
            return [
                finalize_normalized_job(
                    NormalizedJob(
                        provider="remotive",
                        external_id="sched-1",
                        title="Scheduled Remote Eng",
                        company="SchedCo",
                        source_url="https://sched.example/1",
                        description="Python",
                        posted_at=datetime.now(UTC),
                        date_confidence="provider_reported",
                    )
                )
            ]

    class BadProv:
        def is_configured(self):
            return True

        async def fetch(self, board=""):
            raise ValueError("malformed upstream")

    with patch.dict(
        main_module.PROVIDERS,
        {"remotive": GoodProv(), "remoteok": BadProv(), "arbeitnow": GoodProv()},
    ):
        wf1 = client.post("/api/v1/workflows/scheduled-discovery")
        assert wf1.status_code == 201
        data1 = wf1.json()
        assert data1["status"] == "completed"
        assert data1["result"]["failures"] == 1
        assert data1["result"]["found"] >= 1

        # Second call within same hour returns idempotent workflow
        wf2 = client.post("/api/v1/workflows/scheduled-discovery").json()
        assert wf2["id"] == data1["id"]
