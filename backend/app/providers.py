import asyncio
import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx

from .config import settings


@dataclass
class NormalizedJob:
    provider: str
    external_id: str
    title: str
    company: str
    source_url: str
    description: str
    apply_url: str | None = None
    location: str | None = None
    location_normalized: str | None = None
    employment_type: str | None = None
    workplace_type: str | None = None
    work_mode: str | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    posted_at: datetime | None = None
    date_confidence: str = "unknown"
    date_source: str | None = None
    description_hash: str | None = None
    fingerprint: str | None = None


class ProviderError(Exception):
    pass


def normalize_location(loc: str | None) -> str | None:
    if not loc:
        return None
    cleaned = re.sub(r"\s+", " ", loc.strip())
    return cleaned[:300] if cleaned else None


def normalize_work_mode(workplace_type: str | None, location: str | None, title: str, desc: str) -> str:
    combined = f"{workplace_type or ''} {location or ''} {title}".lower()
    if "remote" in combined:
        return "remote"
    if "hybrid" in combined:
        return "hybrid"
    if "on-site" in combined or "onsite" in combined or "in-office" in combined:
        return "onsite"
    if "remote" in desc[:500].lower():
        return "remote"
    return "unknown"


def extract_experience_range(text: str) -> tuple[int | None, int | None]:
    range_match = re.search(r"(\d{1,2})\s*[-–to]+\s*(\d{1,2})\s*\+?\s*years?", text.lower())
    if range_match:
        lo, hi = int(range_match.group(1)), int(range_match.group(2))
        if 0 <= lo <= hi <= 40:
            return lo, hi
    single = re.search(r"(\d{1,2})\+?\s+years?(?:\s+of)?\s+experience", text.lower())
    if single:
        val = int(single.group(1))
        if 0 <= val <= 40:
            return val, None
    return None, None


def compute_description_hash(description: str) -> str:
    normalized = re.sub(r"\s+", " ", description.strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def compute_job_fingerprint(
    company: str, title: str, location_normalized: str | None, description_hash: str
) -> str:
    base = "|".join(
        [
            re.sub(r"\s+", " ", company.strip().lower()),
            re.sub(r"\s+", " ", title.strip().lower()),
            (location_normalized or "").lower(),
            description_hash[:16],
        ]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def finalize_normalized_job(job: NormalizedJob) -> NormalizedJob:
    job.location_normalized = normalize_location(job.location)
    job.work_mode = job.work_mode or normalize_work_mode(
        job.workplace_type, job.location, job.title, job.description
    )
    if job.experience_min is None and job.experience_max is None:
        job.experience_min, job.experience_max = extract_experience_range(job.description)
    job.description_hash = compute_description_hash(job.description)
    job.fingerprint = compute_job_fingerprint(
        job.company, job.title, job.location_normalized, job.description_hash
    )
    if not job.apply_url:
        job.apply_url = job.source_url
    if job.posted_at is None:
        job.date_confidence = "unknown"
    return job


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _parse_epoch_s(value: float | None) -> datetime | None:
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    try:
        return datetime.fromtimestamp(value, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _parse_epoch_ms(value: float | None) -> datetime | None:
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    return _parse_epoch_s(value / 1000.0)


def parse_relative_date(raw: str | None) -> tuple[datetime | None, str]:
    if not raw or not isinstance(raw, str):
        return None, "unknown"
    iso = _parse_iso_dt(raw)
    if iso:
        return iso, "provider_reported"
    lowered = raw.strip().lower()
    now = datetime.now(UTC)
    if "today" in lowered or "just now" in lowered:
        return now, "inferred"
    if "yesterday" in lowered:
        return now - timedelta(days=1), "inferred"
    m = re.search(r"(\d+)\s+(hour|day|week|month)s?\s+ago", lowered)
    if m:
        qty = int(m.group(1))
        unit = m.group(2)
        delta = {
            "hour": timedelta(hours=qty),
            "day": timedelta(days=qty),
            "week": timedelta(weeks=qty),
            "month": timedelta(days=qty * 30),
        }[unit]
        return now - delta, "inferred"
    return None, "unknown"


class PublicAtsProvider:
    name: str
    max_attempts: int = 3

    def is_configured(self) -> bool:
        return True

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        raise NotImplementedError

    async def get_json(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        params: dict[str, str | int] | None = None,
    ) -> dict | list:
        req_headers = {"Accept": "application/json", "User-Agent": "Apply-Maxx/1.0"}
        if headers:
            req_headers.update(headers)
        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            for attempt in range(self.max_attempts):
                try:
                    response = await client.get(url, headers=req_headers, params=params)
                    if response.status_code in {429, 500, 502, 503, 504} and attempt < self.max_attempts - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    response.raise_for_status()
                    return response.json()
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    last_exc = exc
                    if attempt < self.max_attempts - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    raise ProviderError(f"Network/timeout error: {type(exc).__name__}") from exc
                except (httpx.HTTPError, ValueError) as exc:
                    raise ProviderError(f"Provider HTTP/JSON error: {type(exc).__name__}") from None
        raise ProviderError(f"Provider retries exhausted: {type(last_exc).__name__}")

    async def post_json(
        self,
        url: str,
        payload: dict,
        headers: dict[str, str] | None = None,
    ) -> dict:
        req_headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Apply-Maxx/1.0",
        }
        if headers:
            req_headers.update(headers)
        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            for attempt in range(self.max_attempts):
                try:
                    response = await client.post(url, json=payload, headers=req_headers)
                    if response.status_code in {429, 500, 502, 503, 504} and attempt < self.max_attempts - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    response.raise_for_status()
                    return response.json()
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    last_exc = exc
                    if attempt < self.max_attempts - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    raise ProviderError(f"Provider POST network error: {type(exc).__name__}") from exc
                except (httpx.HTTPError, ValueError) as exc:
                    raise ProviderError(f"Provider POST error: {type(exc).__name__}") from None
        raise ProviderError(f"Provider POST retries exhausted: {type(last_exc).__name__}")


class GreenhouseProvider(PublicAtsProvider):
    name = "greenhouse"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        data = await self.get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
        if not isinstance(data, dict):
            raise ProviderError("Unexpected Greenhouse payload")
        results: list[NormalizedJob] = []
        for j in data.get("jobs", []):
            if not isinstance(j, dict) or not j.get("id") or not j.get("title") or not j.get("absolute_url"):
                continue
            loc = j.get("location") or {}
            posted = _parse_iso_dt(j.get("updated_at"))
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["id"]),
                        title=str(j["title"]),
                        company=board,
                        source_url=str(j["absolute_url"]),
                        apply_url=str(j["absolute_url"]),
                        description=str(j.get("content") or ""),
                        location=loc.get("name") if isinstance(loc, dict) else None,
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="greenhouse.updated_at" if posted else None,
                    )
                )
            )
        return results


class LeverProvider(PublicAtsProvider):
    name = "lever"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        data = await self.get_json(f"https://api.lever.co/v0/postings/{board}?mode=json")
        if not isinstance(data, list):
            raise ProviderError("Unexpected Lever payload")
        results: list[NormalizedJob] = []
        for j in data:
            if not isinstance(j, dict) or not j.get("id") or not j.get("text") or not j.get("hostedUrl"):
                continue
            cats = j.get("categories") or {}
            posted = _parse_epoch_ms(j.get("createdAt"))
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["id"]),
                        title=str(j["text"]),
                        company=board,
                        source_url=str(j["hostedUrl"]),
                        apply_url=str(j.get("applyUrl") or j["hostedUrl"]),
                        description=str(j.get("descriptionPlain") or j.get("description") or ""),
                        location=cats.get("location") if isinstance(cats, dict) else None,
                        employment_type=cats.get("commitment") if isinstance(cats, dict) else None,
                        workplace_type=j.get("workplaceType"),
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="lever.createdAt" if posted else None,
                    )
                )
            )
        return results


class AshbyProvider(PublicAtsProvider):
    name = "ashby"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        data = await self.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
        if not isinstance(data, dict):
            raise ProviderError("Unexpected Ashby payload")
        results: list[NormalizedJob] = []
        for j in data.get("jobs", []):
            if not isinstance(j, dict) or not j.get("id") or not j.get("title") or not j.get("jobUrl"):
                continue
            posted = _parse_iso_dt(j.get("publishedAt"))
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["id"]),
                        title=str(j["title"]),
                        company=board,
                        source_url=str(j["jobUrl"]),
                        apply_url=str(j.get("applyUrl") or j["jobUrl"]),
                        description=str(j.get("descriptionPlain") or j.get("descriptionHtml") or ""),
                        location=j.get("location"),
                        employment_type=j.get("employmentType"),
                        workplace_type=j.get("workplaceType"),
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="ashby.publishedAt" if posted else None,
                    )
                )
            )
        return results


class RemotiveProvider(PublicAtsProvider):
    name = "remotive"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        params: dict[str, str | int] = {"limit": 50}
        if board and board.lower() != "all":
            params["search"] = board
        data = await self.get_json("https://remotive.com/api/remote-jobs", params=params)
        if not isinstance(data, dict):
            raise ProviderError("Unexpected Remotive payload")
        results: list[NormalizedJob] = []
        for j in data.get("jobs", []):
            if not isinstance(j, dict) or not j.get("id") or not j.get("title") or not j.get("url"):
                continue
            posted = _parse_iso_dt(j.get("publication_date"))
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["id"]),
                        title=str(j["title"]),
                        company=str(j.get("company_name") or "Remotive Employer"),
                        source_url=str(j["url"]),
                        apply_url=str(j["url"]),
                        description=str(j.get("description") or ""),
                        location=j.get("candidate_required_location") or "Remote",
                        employment_type=j.get("job_type"),
                        workplace_type="remote",
                        work_mode="remote",
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="remotive.publication_date" if posted else None,
                    )
                )
            )
        return results


class RemoteOKProvider(PublicAtsProvider):
    name = "remoteok"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        data = await self.get_json("https://remoteok.com/api")
        if not isinstance(data, list):
            raise ProviderError("Unexpected RemoteOK payload")
        query = board.strip().lower() if board and board.lower() != "all" else ""
        results: list[NormalizedJob] = []
        for j in data:
            if not isinstance(j, dict) or not j.get("id") or not j.get("position"):
                continue
            title = str(j["position"])
            if query and query not in title.lower() and query not in " ".join(j.get("tags") or []).lower():
                continue
            url = str(j.get("url") or f"https://remoteok.com/remote-jobs/{j['id']}")
            posted = _parse_iso_dt(j.get("date")) or _parse_epoch_s(j.get("epoch"))
            sal_min = int(j["salary_min"]) if isinstance(j.get("salary_min"), (int, float)) and j["salary_min"] > 0 else None
            sal_max = int(j["salary_max"]) if isinstance(j.get("salary_max"), (int, float)) and j["salary_max"] > 0 else None
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["id"]),
                        title=title,
                        company=str(j.get("company") or "RemoteOK Employer"),
                        source_url=url,
                        apply_url=str(j.get("apply_url") or url),
                        description=str(j.get("description") or ""),
                        location=j.get("location") or "Remote",
                        workplace_type="remote",
                        work_mode="remote",
                        salary_min=sal_min,
                        salary_max=sal_max,
                        salary_currency="USD" if (sal_min or sal_max) else None,
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="remoteok.date" if posted else None,
                    )
                )
            )
            if len(results) >= 50:
                break
        return results


class ArbeitnowProvider(PublicAtsProvider):
    name = "arbeitnow"

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        data = await self.get_json("https://www.arbeitnow.com/api/job-board-api", params={"page": 1})
        if not isinstance(data, dict):
            raise ProviderError("Unexpected Arbeitnow payload")
        query = board.strip().lower() if board and board.lower() != "all" else ""
        results: list[NormalizedJob] = []
        for j in data.get("data", []):
            if not isinstance(j, dict) or not j.get("slug") or not j.get("title") or not j.get("url"):
                continue
            title = str(j["title"])
            if query and query not in title.lower() and query not in str(j.get("company_name") or "").lower():
                continue
            posted = _parse_epoch_s(j.get("created_at"))
            is_remote = bool(j.get("remote"))
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(j["slug"]),
                        title=title,
                        company=str(j.get("company_name") or "Arbeitnow Employer"),
                        source_url=str(j["url"]),
                        apply_url=str(j["url"]),
                        description=str(j.get("description") or ""),
                        location=j.get("location"),
                        employment_type=", ".join(j.get("job_types") or []) or None,
                        workplace_type="remote" if is_remote else "onsite",
                        work_mode="remote" if is_remote else "onsite",
                        posted_at=posted,
                        date_confidence="provider_reported" if posted else "unknown",
                        date_source="arbeitnow.created_at" if posted else None,
                    )
                )
            )
        return results


class AdzunaProvider(PublicAtsProvider):
    name = "adzuna"

    def is_configured(self) -> bool:
        cfg = settings()
        return bool(cfg.adzuna_app_id and cfg.adzuna_app_key)

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        cfg = settings()
        if not (cfg.adzuna_app_id and cfg.adzuna_app_key):
            raise ProviderError("Adzuna credentials (ADZUNA_APP_ID, ADZUNA_APP_KEY) are not configured")
        country = (cfg.adzuna_country or "in").lower()
        currency = {"in": "INR", "gb": "GBP", "us": "USD", "ca": "CAD", "au": "AUD"}.get(country)
        max_pages = max(1, min(cfg.adzuna_max_pages, 5))
        results: list[NormalizedJob] = []
        seen_ids: set[str] = set()

        for page in range(1, max_pages + 1):
            params: dict[str, str | int] = {
                "app_id": cfg.adzuna_app_id,
                "app_key": cfg.adzuna_app_key,
                "results_per_page": 25,
                "what": board or "software engineer",
            }
            data = await self.get_json(f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}", params=params)
            if not isinstance(data, dict):
                raise ProviderError("Unexpected Adzuna payload")
            page_items = data.get("results", [])
            if not page_items:
                break
            for j in page_items:
                if not isinstance(j, dict) or not j.get("id") or not j.get("title") or not j.get("redirect_url"):
                    continue
                ext_id = str(j["id"])
                if ext_id in seen_ids:
                    continue
                seen_ids.add(ext_id)
                comp = j.get("company") or {}
                loc = j.get("location") or {}
                posted = _parse_iso_dt(j.get("created"))
                sal_min = int(j["salary_min"]) if isinstance(j.get("salary_min"), (int, float)) else None
                sal_max = int(j["salary_max"]) if isinstance(j.get("salary_max"), (int, float)) else None
                results.append(
                    finalize_normalized_job(
                        NormalizedJob(
                            provider=self.name,
                            external_id=ext_id,
                            title=str(j["title"]),
                            company=str(comp.get("display_name") or "Adzuna Employer"),
                            source_url=str(j["redirect_url"]),
                            apply_url=str(j["redirect_url"]),
                            description=str(j.get("description") or ""),
                            location=loc.get("display_name") if isinstance(loc, dict) else None,
                            employment_type=j.get("contract_time"),
                            salary_min=sal_min,
                            salary_max=sal_max,
                            salary_currency=currency if (sal_min or sal_max) else None,
                            posted_at=posted,
                            date_confidence="provider_reported" if posted else "unknown",
                            date_source="adzuna.created" if posted else None,
                        )
                    )
                )
        return results


class JoobleProvider(PublicAtsProvider):
    name = "jooble"

    def is_configured(self) -> bool:
        return bool(settings().jooble_api_key)

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        cfg = settings()
        key = cfg.jooble_api_key
        if not key:
            raise ProviderError("Jooble API key (JOOBLE_API_KEY) is not configured")
        max_pages = max(1, min(cfg.jooble_max_pages, 5))
        results: list[NormalizedJob] = []
        seen_ids: set[str] = set()

        for page in range(1, max_pages + 1):
            payload: dict[str, str | int] = {
                "keywords": board or "software engineer",
                "page": page,
            }
            if cfg.jooble_location:
                payload["location"] = cfg.jooble_location
            base = (cfg.jooble_base_url or "https://in.jooble.org").rstrip("/")
            data = await self.post_json(f"{base}/api/{key}", payload)
            if not isinstance(data, dict):
                raise ProviderError("Unexpected Jooble payload")
            page_jobs = data.get("jobs", [])
            if not page_jobs:
                break
            for j in page_jobs:
                if not isinstance(j, dict) or not j.get("id") or not j.get("title") or not j.get("link"):
                    continue
                ext_id = str(j["id"])
                if ext_id in seen_ids:
                    continue
                seen_ids.add(ext_id)
                posted, conf = parse_relative_date(j.get("updated"))
                results.append(
                    finalize_normalized_job(
                        NormalizedJob(
                            provider=self.name,
                            external_id=ext_id,
                            title=str(j["title"]),
                            company=str(j.get("company") or "Jooble Employer"),
                            source_url=str(j["link"]),
                            apply_url=str(j["link"]),
                            description=str(j.get("snippet") or ""),
                            location=j.get("location") or cfg.jooble_location,
                            employment_type=j.get("type"),
                            posted_at=posted,
                            date_confidence=conf,
                            date_source="jooble.updated" if posted else None,
                        )
                    )
                )
        return results


class USAJobsProvider(PublicAtsProvider):
    name = "usajobs"

    def is_configured(self) -> bool:
        cfg = settings()
        return bool(cfg.usajobs_api_key and cfg.usajobs_user_agent)

    async def fetch(self, board: str = "") -> list[NormalizedJob]:
        cfg = settings()
        if not (cfg.usajobs_api_key and cfg.usajobs_user_agent):
            raise ProviderError("USAJOBS credentials (USAJOBS_API_KEY, USAJOBS_USER_AGENT) are not configured")
        data = await self.get_json(
            "https://data.usajobs.gov/api/search",
            headers={
                "Authorization-Key": cfg.usajobs_api_key,
                "User-Agent": cfg.usajobs_user_agent,
            },
            params={"Keyword": board or "software", "ResultsPerPage": 25},
        )
        items = (data.get("SearchResult") or {}).get("SearchResultItems", []) if isinstance(data, dict) else []
        results: list[NormalizedJob] = []
        for item in items:
            desc = item.get("MatchedObjectDescriptor") or {}
            if not desc.get("PositionID") or not desc.get("PositionTitle") or not desc.get("PositionURI"):
                continue
            posted = _parse_iso_dt(desc.get("PublicationStartDate"))
            locs = desc.get("PositionLocationDisplay")
            results.append(
                finalize_normalized_job(
                    NormalizedJob(
                        provider=self.name,
                        external_id=str(desc["PositionID"]),
                        title=str(desc["PositionTitle"]),
                        company=str(desc.get("OrganizationName") or "US Federal Agency"),
                        source_url=str(desc["PositionURI"]),
                        apply_url=str((desc.get("ApplyURI") or [desc["PositionURI"]])[0]),
                        description=str((desc.get("UserArea") or {}).get("Details", {}).get("JobSummary") or ""),
                        location=str(locs) if locs else None,
                        posted_at=posted,
                        date_confidence="verified" if posted else "unknown",
                        date_source="usajobs.PublicationStartDate" if posted else None,
                    )
                )
            )
        return results


PROVIDERS: dict[str, PublicAtsProvider] = {
    p.name: p
    for p in (
        GreenhouseProvider(),
        LeverProvider(),
        AshbyProvider(),
        RemotiveProvider(),
        RemoteOKProvider(),
        ArbeitnowProvider(),
        AdzunaProvider(),
        JoobleProvider(),
        USAJobsProvider(),
    )
}

SOURCE_CATALOG: list[dict] = [
    {"provider": "greenhouse", "display_name": "Greenhouse", "category": "ats", "integration_method": "Public Job Board API", "requires_board": True, "auth_status": "public_api", "docs": "https://developers.greenhouse.io/job-board.html"},
    {"provider": "lever", "display_name": "Lever", "category": "ats", "integration_method": "Public Postings API", "requires_board": True, "auth_status": "public_api", "docs": "https://hire.lever.co/developer/postings"},
    {"provider": "ashby", "display_name": "Ashby", "category": "ats", "integration_method": "Public Job Board API", "requires_board": True, "auth_status": "public_api", "docs": "https://developers.ashbyhq.com/docs/public-job-posting-api"},
    {"provider": "remotive", "display_name": "Remotive", "category": "remote_board", "integration_method": "Public Remote Jobs API", "requires_board": False, "auth_status": "public_api", "docs": "https://remotive.com/api/remote-jobs"},
    {"provider": "remoteok", "display_name": "RemoteOK", "category": "remote_board", "integration_method": "Public JSON Feed (attributed)", "requires_board": False, "auth_status": "public_api", "docs": "https://remoteok.com/api"},
    {"provider": "arbeitnow", "display_name": "Arbeitnow", "category": "remote_board", "integration_method": "Public Job Board API", "requires_board": False, "auth_status": "public_api", "docs": "https://www.arbeitnow.com/api/job-board-api"},
    {"provider": "adzuna", "display_name": "Adzuna", "category": "aggregator", "integration_method": "Official REST API (ADZUNA_APP_ID + ADZUNA_APP_KEY)", "requires_board": False, "auth_status": "credential_gated", "docs": "https://developer.adzuna.com/"},
    {"provider": "jooble", "display_name": "Jooble", "category": "aggregator", "integration_method": "Official REST API (JOOBLE_API_KEY)", "requires_board": False, "auth_status": "credential_gated", "docs": "https://jooble.org/api/about"},
    {"provider": "usajobs", "display_name": "USAJOBS", "category": "government", "integration_method": "Official REST API (USAJOBS_API_KEY + USAJOBS_USER_AGENT)", "requires_board": False, "auth_status": "credential_gated", "docs": "https://developer.usajobs.gov/"},
    {"provider": "wellfound", "display_name": "Wellfound", "category": "startup_board", "integration_method": "Partner API required (no unauthenticated public feed)", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://wellfound.com/"},
    {"provider": "yc_work_at_a_startup", "display_name": "YC Work at a Startup", "category": "startup_board", "integration_method": "No official public API; awaiting authorization", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.workatastartup.com/"},
    {"provider": "linkedin", "display_name": "LinkedIn", "category": "india_and_global", "integration_method": "Partner API only; user-provided job URLs supported", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://learn.microsoft.com/en-us/linkedin/talent/"},
    {"provider": "naukri", "display_name": "Naukri.com", "category": "india_portal", "integration_method": "Partner API required; anti-bot/login protected", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.naukri.com/"},
    {"provider": "internshala", "display_name": "Internshala", "category": "india_portal", "integration_method": "No public API; awaiting authorization", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://internshala.com/"},
    {"provider": "indeed", "display_name": "Indeed", "category": "india_and_global", "integration_method": "Indeed Partner/Publisher API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://developer.indeed.com/"},
    {"provider": "foundit", "display_name": "Foundit", "category": "india_portal", "integration_method": "Enterprise partner API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.foundit.in/"},
    {"provider": "cutshort", "display_name": "Cutshort", "category": "india_portal", "integration_method": "Partner API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://cutshort.io/"},
    {"provider": "iimjobs", "display_name": "iimjobs", "category": "india_portal", "integration_method": "Partner API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.iimjobs.com/"},
    {"provider": "hirist", "display_name": "Hirist", "category": "india_portal", "integration_method": "Partner API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.hirist.tech/"},
    {"provider": "instahyre", "display_name": "Instahyre", "category": "india_portal", "integration_method": "Partner API required", "requires_board": False, "auth_status": "awaiting_authorization", "docs": "https://www.instahyre.com/"},
]
