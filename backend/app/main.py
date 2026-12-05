import re
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, HttpUrl
from pypdf import PdfReader
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .ai import (
    build_outreach_draft,
    build_tailored_resume_markdown,
    extract_job_requirements,
)
from .config import settings
from .database import Base, SessionLocal, db_session, engine
from .logging_utils import configure_logging
from .matching import deterministic_match
from .models import (
    AgentRun,
    Application,
    ApplicationEvent,
    CandidateFact,
    CandidateProfile,
    Company,
    DismissedJob,
    Job,
    JobMatch,
    OutreachContact,
    OutreachDraft,
    ResumeArtifact,
    ResumeUpload,
    SavedJob,
    User,
)
from .orchestration import (
    compute_payload_hash,
    invalidate_stale_approvals,
    record_audit,
    recover_interrupted_workflows,
    run_discovery_agent,
)
from .pdf_export import render_resume_pdf
from .phase8_routes import router as phase8_router
from .phase12_routes import router as phase12_router
from .providers import PROVIDERS  # noqa: F401
from .rate_limit import enforce_rate_limit
from .security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    current_user,
    hash_password,
    issue_csrf_token,
    issue_session,
    verify_csrf,
    verify_password,
)
from .storage import ensure_bucket, private_bytes, put_private_bytes, signed_download, signed_upload

logger = configure_logging()

ALLOWED_APPLICATION_STATUSES = {
    "Interested",
    "Preparing",
    "Awaiting Approval",
    "Ready to apply",
    "Applied",
    "Submission Unverified",
    "Submitted",
    "Assessment",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
}
RETRYABLE_RUN_TYPES = {"job_discovery", "matching"}
ALLOWED_TEMPLATE_TYPES = {"recruiter", "founder", "referral"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        recover_interrupted_workflows(db)
    finally:
        db.close()
    try:
        ensure_bucket()
    except (ClientError, BotoCoreError, RuntimeError, OSError) as exc:
        logger.warning("Storage bucket provisioning skipped: %s", type(exc).__name__)
    yield


_cfg = settings()
app = FastAPI(
    title="Apply-Maxx API",
    version="0.2.0",
    lifespan=lifespan,
    docs_url=None if _cfg.is_production else "/docs",
    redoc_url=None if _cfg.is_production else "/redoc",
    openapi_url=None if _cfg.is_production else "/openapi.json",
    dependencies=[Depends(enforce_rate_limit), Depends(verify_csrf)],
)
app.include_router(phase8_router)
app.include_router(phase12_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[_cfg.normalized_app_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
    expose_headers=["X-Total-Count", "X-CSRF-Token"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())
    logger.error(
        "Unhandled exception: %s",
        type(exc).__name__,
        extra={"request_id": request_id, "path": request.url.path, "status_code": 500},
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": request_id},
    )


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class ProfileInput(BaseModel):
    full_name: str | None = None
    headline: str | None = None
    linkedin_url: HttpUrl | None = None


class FactInput(BaseModel):
    category: str = Field(max_length=80)
    value: str = Field(min_length=1, max_length=10000)
    approved: bool = False


class FactPatchInput(BaseModel):
    category: str | None = Field(default=None, max_length=80)
    value: str | None = Field(default=None, min_length=1, max_length=10000)
    approved: bool | None = None


class ResumeRequest(BaseModel):
    filename: str = Field(pattern=r"(?i)^.+\.pdf$")
    size_bytes: int = Field(gt=0, le=5 * 1024 * 1024)


class ApplicationInput(BaseModel):
    job_id: str
    notes: str | None = Field(default=None, max_length=10000)


class ApplicationPatchInput(BaseModel):
    status: str | None = None
    notes: str | None = Field(default=None, max_length=10000)
    next_action: str | None = Field(default=None, max_length=300)
    follow_up_at: datetime | None = None


class DiscoverRequest(BaseModel):
    provider: str
    board: str = Field(default="", pattern=r"^[A-Za-z0-9_.-]*$")


class ResumeArtifactCreateInput(BaseModel):
    content_markdown: str | None = Field(default=None, max_length=50000)


class OutreachContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=160)
    company: str = Field(min_length=1, max_length=255)
    profile_url: HttpUrl | None = None
    email: EmailStr | None = None
    provenance: str = Field(default="user_provided", min_length=1, max_length=300)


class OutreachDraftCreateInput(BaseModel):
    contact_id: str
    job_id: str | None = None
    template_type: str = Field(default="recruiter")


class OutreachDraftPatchInput(BaseModel):
    subject: str | None = Field(default=None, min_length=1, max_length=300)
    body: str | None = Field(default=None, min_length=1, max_length=20000)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _set_auth_cookies(response: Response, user_id: str) -> None:
    cfg = settings()
    https_only = cfg.effective_https_only
    same_site = cfg.effective_same_site
    csrf_token = issue_csrf_token()
    response.set_cookie(
        SESSION_COOKIE,
        issue_session(user_id),
        httponly=True,
        secure=https_only,
        samesite=same_site,
        max_age=604800,
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=https_only,
        samesite=same_site,
        max_age=604800,
        path="/",
    )
    response.headers["X-CSRF-Token"] = csrf_token


def profile_for(db: Session, user: User) -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


def user_data(user: User) -> dict:
    return {"id": user.id, "email": user.email}


def fact_data(fact: CandidateFact) -> dict:
    return {
        "id": fact.id,
        "category": fact.category,
        "value": fact.value,
        "source": fact.source,
        "approved": fact.approved,
        "created_at": fact.created_at,
    }


def job_data(
    job: Job,
    company_name: str | None,
    saved: bool,
    match_score: int | None = None,
) -> dict:
    return {
        "id": job.id,
        "external_id": job.external_id,
        "source_provider": job.provider,
        "source_job_id": job.external_id,
        "title": job.title,
        "company": company_name or "Unknown company",
        "location": job.location,
        "location_normalized": job.location_normalized,
        "description": job.description,
        "employment_type": job.employment_type,
        "workplace_type": job.workplace_type,
        "work_mode": job.work_mode,
        "experience_min": job.experience_min,
        "experience_max": job.experience_max,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "provider": job.provider,
        "source_url": job.source_url,
        "apply_url": job.apply_url or job.source_url,
        "posted_at": job.posted_at,
        "first_seen_at": job.first_seen_at,
        "last_seen_at": job.last_seen_at,
        "date_confidence": job.date_confidence,
        "date_source": job.date_source,
        "saved": saved,
        "match_score": match_score,
    }


def match_data(match: JobMatch, facts_by_id: dict[str, CandidateFact]) -> dict:
    meta = match.metadata_json or {}
    evidence_facts = [
        fact_data(facts_by_id[fid]) for fid in (match.evidence_fact_ids or []) if fid in facts_by_id
    ]
    return {
        "job_id": match.job_id,
        "score": match.score,
        "required_coverage": match.required_coverage,
        "preferred_coverage": meta.get("preferred_coverage", 0),
        "evidence_fact_ids": match.evidence_fact_ids or [],
        "evidence_facts": evidence_facts,
        "missing_terms": meta.get("missing_terms", []),
        "explanation": match.explanation,
        "policy_version": meta.get("policy_version", "deterministic-v1"),
        "model_version": meta.get("model_version", "deterministic"),
        "extracted_requirements": meta.get("extracted_requirements"),
        "created_at": match.created_at,
    }


def application_data(app_row: Application, job: Job | None, company_name: str | None) -> dict:
    return {
        "id": app_row.id,
        "job_id": app_row.job_id,
        "job_title": job.title if job else "Unknown role",
        "company": company_name or "Unknown company",
        "provider": job.provider if job else None,
        "source_url": job.source_url if job else None,
        "apply_url": (job.apply_url or job.source_url) if job else None,
        "status": app_row.status,
        "notes": app_row.notes,
        "next_action": app_row.next_action,
        "follow_up_at": app_row.follow_up_at,
        "submitted_at": app_row.submitted_at,
        "created_at": app_row.created_at,
    }


def agent_run_data(run: AgentRun) -> dict:
    meta = run.metadata_json or {}
    retryable = run.run_type in RETRYABLE_RUN_TYPES and bool(meta)
    return {
        "id": run.id,
        "type": run.run_type,
        "status": run.status,
        "summary": run.summary,
        "error_message": run.error_message,
        "metadata": meta,
        "created_at": run.created_at,
        "completed_at": run.completed_at,
        "retryable": retryable,
    }


def artifact_data(art: ResumeArtifact) -> dict:
    return {
        "id": art.id,
        "job_id": art.job_id,
        "profile_version": art.profile_version,
        "version": art.version,
        "title": art.title,
        "content_markdown": art.content_markdown,
        "source_fact_ids": art.source_fact_ids or [],
        "missing_warnings": art.missing_warnings or [],
        "stored_in_object_storage": bool(art.object_key),
        "created_at": art.created_at,
    }


def contact_data(c: OutreachContact) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "role": c.role,
        "company": c.company,
        "profile_url": c.profile_url,
        "email": c.email,
        "provenance": c.provenance,
        "created_at": c.created_at,
    }


def draft_data(d: OutreachDraft) -> dict:
    return {
        "id": d.id,
        "contact_id": d.contact_id,
        "job_id": d.job_id,
        "template_type": d.template_type,
        "subject": d.subject,
        "body": d.body,
        "source_fact_ids": d.source_fact_ids or [],
        "status": d.status,
        "approved_at": d.approved_at,
        "gmail_ready": d.gmail_ready,
        "created_at": d.created_at,
        "updated_at": d.updated_at,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/auth/csrf")
def get_csrf_token(response: Response):
    cfg = settings()
    token = issue_csrf_token()
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=cfg.effective_https_only,
        samesite=cfg.effective_same_site,
        max_age=604800,
        path="/",
    )
    response.headers["X-CSRF-Token"] = token
    return {"csrf_token": token}


@app.post("/api/v1/auth/sign-up", status_code=201)
def sign_up(payload: Credentials, response: Response, db: Session = Depends(db_session)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    profile_for(db, user)
    db.commit()
    _set_auth_cookies(response, user.id)
    return user_data(user)


@app.post("/api/v1/auth/sign-in")
def sign_in(payload: Credentials, response: Response, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    _set_auth_cookies(response, user.id)
    return user_data(user)


@app.post("/api/v1/auth/sign-out", status_code=204)
def sign_out(response: Response):
    cfg = settings()
    response.delete_cookie(
        SESSION_COOKIE, path="/", secure=cfg.effective_https_only, samesite=cfg.effective_same_site
    )
    response.delete_cookie(
        CSRF_COOKIE, path="/", secure=cfg.effective_https_only, samesite=cfg.effective_same_site
    )


@app.get("/api/v1/me")
def me(user: User = Depends(current_user)):
    return user_data(user)


@app.get("/api/v1/profile")
def get_profile(user: User = Depends(current_user), db: Session = Depends(db_session)):
    p = profile_for(db, user)
    return {
        "id": p.id,
        "full_name": p.full_name,
        "headline": p.headline,
        "linkedin_url": p.linkedin_url,
        "version": p.version,
    }


@app.put("/api/v1/profile")
def update_profile(payload: ProfileInput, user: User = Depends(current_user), db: Session = Depends(db_session)):
    p = profile_for(db, user)
    p.full_name = payload.full_name
    p.headline = payload.headline
    p.linkedin_url = str(payload.linkedin_url) if payload.linkedin_url else None
    p.version += 1
    db.commit()
    return get_profile(user, db)


@app.get("/api/v1/profile/facts")
def list_facts(user: User = Depends(current_user), db: Session = Depends(db_session)):
    p = profile_for(db, user)
    return [fact_data(f) for f in p.facts]


@app.post("/api/v1/profile/facts", status_code=201)
def create_fact(payload: FactInput, user: User = Depends(current_user), db: Session = Depends(db_session)):
    p = profile_for(db, user)
    fact = CandidateFact(
        profile_id=p.id,
        category=payload.category,
        value=payload.value,
        approved=payload.approved,
    )
    db.add(fact)
    p.version += 1
    db.commit()
    db.refresh(fact)
    return fact_data(fact)


@app.patch("/api/v1/profile/facts/{fact_id}")
def edit_fact(
    fact_id: str,
    payload: FactPatchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    p = profile_for(db, user)
    fact = db.scalar(select(CandidateFact).where(CandidateFact.id == fact_id, CandidateFact.profile_id == p.id))
    if not fact:
        raise HTTPException(404, "Fact not found")
    if payload.category is not None:
        fact.category = payload.category
    if payload.value is not None:
        fact.value = payload.value
    if payload.approved is not None:
        fact.approved = payload.approved
    p.version += 1
    db.commit()
    db.refresh(fact)
    return fact_data(fact)


@app.delete("/api/v1/profile/facts/{fact_id}", status_code=204)
def delete_fact(fact_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    p = profile_for(db, user)
    fact = db.scalar(select(CandidateFact).where(CandidateFact.id == fact_id, CandidateFact.profile_id == p.id))
    if not fact:
        raise HTTPException(404, "Fact not found")
    db.delete(fact)
    p.version += 1
    db.commit()


@app.get("/api/v1/profile/resumes")
def list_resumes(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(ResumeUpload).where(ResumeUpload.user_id == user.id).order_by(ResumeUpload.created_at.desc())
    ).all()
    return [
        {
            "id": r.id,
            "filename": r.filename,
            "content_type": r.content_type,
            "size_bytes": r.size_bytes,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@app.post("/api/v1/profile/resume", status_code=201)
def request_resume_upload(
    payload: ResumeRequest,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    key = f"resumes/{user.id}/{datetime.now().timestamp()}-{re.sub(r'[^A-Za-z0-9._-]', '_', payload.filename)}"
    upload = ResumeUpload(
        user_id=user.id,
        object_key=key,
        filename=payload.filename,
        content_type="application/pdf",
        size_bytes=payload.size_bytes,
        status="awaiting_upload",
    )
    db.add(upload)
    db.commit()
    try:
        url = signed_upload(key, "application/pdf")
    except RuntimeError:
        raise HTTPException(503, "Private storage is not configured")
    return {"resume_id": upload.id, "upload_url": url, "expires_in_seconds": 600}


@app.get("/api/v1/profile/resume/{resume_id}/download")
def download_resume(resume_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    item = db.scalar(select(ResumeUpload).where(ResumeUpload.id == resume_id, ResumeUpload.user_id == user.id))
    if not item:
        raise HTTPException(404, "Resume not found")
    try:
        return {"download_url": signed_download(item.object_key), "expires_in_seconds": 300}
    except RuntimeError:
        raise HTTPException(503, "Private storage is not configured")


@app.post("/api/v1/profile/resume/{resume_id}/complete")
def complete_resume_upload(resume_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    item = db.scalar(select(ResumeUpload).where(ResumeUpload.id == resume_id, ResumeUpload.user_id == user.id))
    if not item:
        raise HTTPException(404, "Resume not found")
    try:
        content = private_bytes(item.object_key)
        if len(content) > 5 * 1024 * 1024 or not content.startswith(b"%PDF-"):
            raise ValueError("not a permitted PDF")
        extracted = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages).strip()
    except (RuntimeError, ValueError, OSError):
        item.status = "rejected"
        db.commit()
        raise HTTPException(422, "The uploaded file is not a readable PDF within the 5 MB limit")
    item.extracted_text, item.status = extracted[:100_000], "parsed"
    if extracted:
        db.add(
            CandidateFact(
                profile_id=profile_for(db, user).id,
                category="resume_extraction",
                value=extracted[:10_000],
                source="resume",
                approved=False,
            )
        )
    db.commit()
    return {"status": item.status, "draft_fact_created": bool(extracted), "characters_extracted": len(extracted)}


@app.get("/api/v1/jobs")
def list_jobs(
    response: Response,
    q: str | None = Query(default=None, max_length=200),
    provider: str | None = Query(default=None, max_length=40),
    freshness: str = Query(default="all", max_length=20),
    work_mode: str | None = Query(default=None, max_length=40),
    employment_type: str | None = Query(default=None, max_length=80),
    location: str | None = Query(default=None, max_length=120),
    company: str | None = Query(default=None, max_length=120),
    experience_max: int | None = Query(default=None, ge=0, le=40),
    salary_min: int | None = Query(default=None, ge=0),
    min_score: int | None = Query(default=None, ge=0, le=100),
    sort: str = Query(default="newest", max_length=30),
    saved_only: bool = Query(default=False),
    exclude_dismissed: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    saved_ids = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user.id)))
    dismissed_ids = (
        set(db.scalars(select(DismissedJob.job_id).where(DismissedJob.user_id == user.id)))
        if exclude_dismissed
        else set()
    )
    match_sub = (
        select(JobMatch.job_id, JobMatch.score)
        .where(JobMatch.user_id == user.id)
        .subquery()
    )
    stmt = (
        select(Job, Company.name, match_sub.c.score)
        .outerjoin(Company, Job.company_id == Company.id)
        .outerjoin(match_sub, Job.id == match_sub.c.job_id)
    )
    count_stmt = (
        select(func.count(Job.id))
        .outerjoin(Company, Job.company_id == Company.id)
        .outerjoin(match_sub, Job.id == match_sub.c.job_id)
    )

    conditions = []
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                Job.title.ilike(pattern),
                Job.location.ilike(pattern),
                Company.name.ilike(pattern),
                Job.description.ilike(pattern),
            )
        )
    if provider:
        conditions.append(Job.provider == provider)
    if work_mode:
        conditions.append(Job.work_mode == work_mode)
    if employment_type:
        conditions.append(Job.employment_type.ilike(f"%{employment_type.strip()}%"))
    if location:
        loc_pat = f"%{location.strip()}%"
        conditions.append(or_(Job.location.ilike(loc_pat), Job.location_normalized.ilike(loc_pat)))
    if company:
        conditions.append(Company.name.ilike(f"%{company.strip()}%"))
    if experience_max is not None:
        conditions.append(or_(Job.experience_min.is_(None), Job.experience_min <= experience_max))
    if salary_min is not None:
        conditions.append(or_(Job.salary_max >= salary_min, Job.salary_min >= salary_min))
    if min_score is not None:
        conditions.append(match_sub.c.score >= min_score)

    freshness_deltas = {
        "24h": timedelta(hours=24),
        "3d": timedelta(days=3),
        "7d": timedelta(days=7),
        "14d": timedelta(days=14),
        "30d": timedelta(days=30),
    }
    if freshness in freshness_deltas:
        cutoff = utc_now() - freshness_deltas[freshness]
        conditions.append(Job.posted_at.is_not(None))
        conditions.append(Job.posted_at >= cutoff)
    elif freshness == "unknown":
        conditions.append(Job.posted_at.is_(None))

    if saved_only:
        if not saved_ids:
            response.headers["X-Total-Count"] = "0"
            return []
        conditions.append(Job.id.in_(saved_ids))
    if dismissed_ids:
        conditions.append(~Job.id.in_(dismissed_ids))

    for cond in conditions:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if sort == "oldest":
        order_clauses = [Job.posted_at.asc().nulls_last(), Job.last_seen_at.asc()]
    elif sort == "best_match":
        order_clauses = [match_sub.c.score.desc().nulls_last(), Job.posted_at.desc().nulls_last()]
    elif sort == "company":
        order_clauses = [Company.name.asc().nulls_last(), Job.last_seen_at.desc()]
    elif sort == "source":
        order_clauses = [Job.provider.asc(), Job.last_seen_at.desc()]
    else:
        order_clauses = [Job.posted_at.desc().nulls_last(), Job.last_seen_at.desc()]

    total = db.scalar(count_stmt) or 0
    response.headers["X-Total-Count"] = str(total)
    rows = db.execute(stmt.order_by(*order_clauses).limit(limit).offset(offset)).all()
    return [job_data(job, company_name, job.id in saved_ids, score) for job, company_name, score in rows]


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    row = db.execute(
        select(Job, Company.name).outerjoin(Company, Job.company_id == Company.id).where(Job.id == job_id)
    ).first()
    if not row:
        raise HTTPException(404, "Job not found")
    job, company_name = row
    is_saved = bool(db.scalar(select(SavedJob.id).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)))
    return job_data(job, company_name, is_saved)


async def _run_discovery(payload: DiscoverRequest, user: User, db: Session) -> dict:
    res = await run_discovery_agent(db, user.id, payload.provider, payload.board)
    return {"found": res["found"], "created": res["created"]}


@app.post("/api/v1/jobs/discover")
async def discover(payload: DiscoverRequest, user: User = Depends(current_user), db: Session = Depends(db_session)):
    return await _run_discovery(payload, user, db)


@app.post("/api/v1/jobs/{job_id}/save", status_code=201)
def save_job(job_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Job not found")
    if not db.scalar(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)):
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()
    return {"saved": True}


@app.delete("/api/v1/jobs/{job_id}/save")
def unsave_job(job_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    saved = db.scalar(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id))
    if saved:
        db.delete(saved)
        db.commit()
    return {"saved": False}


async def _run_matching(job_id: str, user: User, db: Session) -> dict:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    started_at = utc_now()
    p = profile_for(db, user)
    extracted, model_used = await extract_job_requirements(job, db=db, user_id=user.id)
    result = deterministic_match(job, p.facts, extracted=extracted, model_used=model_used)
    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job_id))
    meta = {
        "missing_terms": result["missing_terms"],
        "preferred_coverage": result["preferred_coverage"],
        "policy_version": result["policy_version"],
        "model_version": result["model_version"],
        "extracted_requirements": extracted.model_dump(),
    }
    if not match:
        match = JobMatch(
            user_id=user.id,
            job_id=job_id,
            score=result["score"],
            required_coverage=result["required_coverage"],
            explanation=result["explanation"],
            evidence_fact_ids=result["evidence_fact_ids"],
            metadata_json=meta,
        )
        db.add(match)
        db.flush()
    else:
        match.score = result["score"]
        match.required_coverage = result["required_coverage"]
        match.explanation = result["explanation"]
        match.evidence_fact_ids = result["evidence_fact_ids"]
        match.metadata_json = meta
    db.add(
        AgentRun(
            user_id=user.id,
            run_type="matching",
            status="completed",
            summary=result["explanation"],
            metadata_json={"job_id": job_id},
            created_at=started_at,
            completed_at=utc_now(),
        )
    )
    db.commit()
    db.refresh(match)
    facts_by_id = {f.id: f for f in p.facts if f.approved}
    return match_data(match, facts_by_id)


@app.post("/api/v1/jobs/{job_id}/match")
async def match_job(job_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    return await _run_matching(job_id, user, db)


@app.get("/api/v1/jobs/{job_id}/match")
def get_job_match(job_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job_id))
    if not match:
        raise HTTPException(404, "Match not found")
    p = profile_for(db, user)
    facts_by_id = {f.id: f for f in p.facts if f.approved}
    return match_data(match, facts_by_id)


@app.get("/api/v1/matches")
def list_matches(user: User = Depends(current_user), db: Session = Depends(db_session)):
    matches = db.scalars(
        select(JobMatch).where(JobMatch.user_id == user.id).order_by(JobMatch.created_at.desc())
    ).all()
    p = profile_for(db, user)
    facts_by_id = {f.id: f for f in p.facts if f.approved}
    return [match_data(m, facts_by_id) for m in matches]


# --- Resume Studio ---


@app.get("/api/v1/resume-artifacts")
def list_resume_artifacts(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(ResumeArtifact)
        .where(ResumeArtifact.user_id == user.id)
        .order_by(ResumeArtifact.created_at.desc())
    ).all()
    return [artifact_data(a) for a in rows]


@app.post("/api/v1/jobs/{job_id}/resume-artifacts", status_code=201)
def create_resume_artifact(
    job_id: str,
    payload: ResumeArtifactCreateInput | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    p = profile_for(db, user)
    approved_facts = [f for f in p.facts if f.approved]
    if not approved_facts:
        raise HTTPException(422, "Approve at least one candidate fact before generating a tailored resume")

    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job_id))
    missing_terms = (match.metadata_json or {}).get("missing_terms", []) if match else []

    generated_md, warnings = build_tailored_resume_markdown(p, approved_facts, job, missing_terms)
    final_md = payload.content_markdown.strip() if payload and payload.content_markdown else generated_md

    latest_ver = db.scalar(
        select(func.max(ResumeArtifact.version)).where(
            ResumeArtifact.user_id == user.id, ResumeArtifact.job_id == job_id
        )
    )
    next_ver = (latest_ver or 0) + 1
    title = f"{job.title} — Tailored Resume v{next_ver}"

    pdf_bytes = render_resume_pdf(title, final_md)
    object_key: str | None = f"artifacts/{user.id}/{job_id}/v{next_ver}.pdf"
    try:
        put_private_bytes(object_key, pdf_bytes, "application/pdf")
    except (RuntimeError, BotoCoreError, ClientError):
        object_key = None

    artifact = ResumeArtifact(
        user_id=user.id,
        job_id=job_id,
        profile_version=p.version,
        version=next_ver,
        title=title,
        content_markdown=final_md,
        source_fact_ids=[f.id for f in approved_facts],
        missing_warnings=warnings,
        object_key=object_key,
    )
    db.add(artifact)
    db.add(
        AgentRun(
            user_id=user.id,
            run_type="resume_generation",
            status="completed",
            summary=f"Generated immutable {title} from {len(approved_facts)} approved fact(s).",
            metadata_json={"job_id": job_id, "version": next_ver},
            completed_at=utc_now(),
        )
    )
    db.commit()
    db.refresh(artifact)
    return artifact_data(artifact)


@app.get("/api/v1/resume-artifacts/{artifact_id}")
def get_resume_artifact(artifact_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    art = db.scalar(
        select(ResumeArtifact).where(ResumeArtifact.id == artifact_id, ResumeArtifact.user_id == user.id)
    )
    if not art:
        raise HTTPException(404, "Resume artifact not found")
    return artifact_data(art)


@app.get("/api/v1/resume-artifacts/{artifact_id}/download")
def download_resume_artifact(
    artifact_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)
):
    art = db.scalar(
        select(ResumeArtifact).where(ResumeArtifact.id == artifact_id, ResumeArtifact.user_id == user.id)
    )
    if not art:
        raise HTTPException(404, "Resume artifact not found")
    pdf_bytes = render_resume_pdf(art.title, art.content_markdown)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", art.title).strip("_") or "resume"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


# --- Outreach Studio ---


@app.get("/api/v1/outreach/contacts")
def list_outreach_contacts(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(OutreachContact)
        .where(OutreachContact.user_id == user.id)
        .order_by(OutreachContact.created_at.desc())
    ).all()
    return [contact_data(c) for c in rows]


@app.post("/api/v1/outreach/contacts", status_code=201)
def create_outreach_contact(
    payload: OutreachContactInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    contact = OutreachContact(
        user_id=user.id,
        name=payload.name.strip(),
        role=payload.role.strip(),
        company=payload.company.strip(),
        profile_url=str(payload.profile_url) if payload.profile_url else None,
        email=str(payload.email) if payload.email else None,
        provenance=payload.provenance.strip(),
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact_data(contact)


@app.get("/api/v1/outreach/drafts")
def list_outreach_drafts(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(OutreachDraft)
        .where(OutreachDraft.user_id == user.id)
        .order_by(OutreachDraft.created_at.desc())
    ).all()
    return [draft_data(d) for d in rows]


@app.post("/api/v1/outreach/drafts", status_code=201)
def create_outreach_draft(
    payload: OutreachDraftCreateInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    if payload.template_type not in ALLOWED_TEMPLATE_TYPES:
        raise HTTPException(422, f"Unsupported template_type. Allowed: {sorted(ALLOWED_TEMPLATE_TYPES)}")
    contact = db.scalar(
        select(OutreachContact).where(
            OutreachContact.id == payload.contact_id, OutreachContact.user_id == user.id
        )
    )
    if not contact:
        raise HTTPException(404, "Outreach contact not found")
    job = db.get(Job, payload.job_id) if payload.job_id else None
    if payload.job_id and not job:
        raise HTTPException(404, "Job not found")

    p = profile_for(db, user)
    approved_facts = [f for f in p.facts if f.approved]
    subject, body = build_outreach_draft(
        template_type=payload.template_type,
        contact_name=contact.name,
        contact_role=contact.role,
        company=contact.company,
        profile=p,
        approved_facts=approved_facts,
        job=job,
    )
    draft = OutreachDraft(
        user_id=user.id,
        contact_id=contact.id,
        job_id=job.id if job else None,
        template_type=payload.template_type,
        subject=subject,
        body=body,
        source_fact_ids=[f.id for f in approved_facts[:2]],
        status="draft",
        gmail_ready=False,
    )
    db.add(draft)
    db.add(
        AgentRun(
            user_id=user.id,
            run_type="outreach_draft",
            status="completed",
            summary=f"Created {payload.template_type} draft for {contact.name} at {contact.company}.",
            metadata_json={"contact_id": contact.id, "template_type": payload.template_type},
            completed_at=utc_now(),
        )
    )
    db.commit()
    db.refresh(draft)
    return draft_data(draft)


@app.patch("/api/v1/outreach/drafts/{draft_id}")
def update_outreach_draft(
    draft_id: str,
    payload: OutreachDraftPatchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    draft = db.scalar(
        select(OutreachDraft).where(OutreachDraft.id == draft_id, OutreachDraft.user_id == user.id)
    )
    if not draft:
        raise HTTPException(404, "Outreach draft not found")
    if payload.subject is not None:
        draft.subject = payload.subject.strip()
    if payload.body is not None:
        draft.body = payload.body.strip()
    draft.status = "draft"
    draft.approved_at = None
    draft.gmail_ready = False
    draft.updated_at = utc_now()
    current_hash = compute_payload_hash(
        {
            "action_type": "outreach_send",
            "resource_id": draft.id,
            "subject": draft.subject,
            "body": draft.body,
            "source_fact_ids": draft.source_fact_ids,
        }
    )
    invalidate_stale_approvals(db, user.id, draft.id, current_hash)
    db.commit()
    db.refresh(draft)
    return draft_data(draft)


@app.post("/api/v1/outreach/drafts/{draft_id}/approve")
def approve_outreach_draft(
    draft_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    draft = db.scalar(
        select(OutreachDraft).where(OutreachDraft.id == draft_id, OutreachDraft.user_id == user.id)
    )
    if not draft:
        raise HTTPException(404, "Outreach draft not found")
    draft.status = "approved"
    draft.approved_at = utc_now()
    draft.gmail_ready = True
    draft.updated_at = utc_now()
    record_audit(db, user.id, "candidate", "outreach_draft_approved", "outreach_draft", draft.id)
    db.commit()
    db.refresh(draft)
    return draft_data(draft)


# --- Applications ---


@app.get("/api/v1/applications")
def list_applications(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.execute(
        select(Application, Job, Company.name)
        .outerjoin(Job, Application.job_id == Job.id)
        .outerjoin(Company, Job.company_id == Company.id)
        .where(Application.user_id == user.id)
        .order_by(Application.created_at.desc())
    ).all()
    return [application_data(app_row, job, company_name) for app_row, job, company_name in rows]


@app.post("/api/v1/applications", status_code=201)
def create_application(
    payload: ApplicationInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    job = db.get(Job, payload.job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if db.scalar(select(Application).where(Application.user_id == user.id, Application.job_id == payload.job_id)):
        raise HTTPException(409, "Application already exists")
    item = Application(user_id=user.id, job_id=payload.job_id, notes=payload.notes)
    db.add(item)
    db.flush()
    db.add(
        ApplicationEvent(
            application_id=item.id,
            user_id=user.id,
            event_type="created",
            to_status=item.status,
            note=payload.notes or "Preparation record created. External submission is disabled.",
        )
    )
    db.commit()
    db.refresh(item)
    company = db.get(Company, job.company_id) if job.company_id else None
    return application_data(item, job, company.name if company else None)


@app.patch("/api/v1/applications/{application_id}")
def update_application(
    application_id: str,
    payload: ApplicationPatchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    item = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user.id)
    )
    if not item:
        raise HTTPException(404, "Application not found")
    prev_status = item.status
    if payload.status is not None:
        if payload.status not in ALLOWED_APPLICATION_STATUSES:
            raise HTTPException(422, f"Invalid status. Allowed: {sorted(ALLOWED_APPLICATION_STATUSES)}")
        item.status = payload.status
        if payload.status in {"Applied", "Submitted"} and item.submitted_at is None:
            item.submitted_at = utc_now()
    if payload.notes is not None:
        item.notes = payload.notes
    if payload.next_action is not None:
        item.next_action = payload.next_action.strip() or None
    if payload.follow_up_at is not None:
        item.follow_up_at = payload.follow_up_at
    if payload.status is not None and payload.status != prev_status:
        db.add(
            ApplicationEvent(
                application_id=item.id,
                user_id=user.id,
                event_type="status_changed",
                from_status=prev_status,
                to_status=item.status,
                note=payload.notes,
            )
        )
    elif payload.notes is not None:
        db.add(
            ApplicationEvent(
                application_id=item.id,
                user_id=user.id,
                event_type="note_updated",
                from_status=item.status,
                to_status=item.status,
                note=payload.notes,
            )
        )
    db.commit()
    db.refresh(item)
    job = db.get(Job, item.job_id)
    company = db.get(Company, job.company_id) if job and job.company_id else None
    return application_data(item, job, company.name if company else None)


@app.get("/api/v1/applications/{application_id}/events")
def list_application_events(
    application_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    item = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user.id)
    )
    if not item:
        raise HTTPException(404, "Application not found")
    events = db.scalars(
        select(ApplicationEvent)
        .where(ApplicationEvent.application_id == item.id, ApplicationEvent.user_id == user.id)
        .order_by(ApplicationEvent.created_at.desc())
    ).all()
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "from_status": e.from_status,
            "to_status": e.to_status,
            "note": e.note,
            "created_at": e.created_at,
        }
        for e in events
    ]


@app.get("/api/v1/agent-runs")
def agent_runs(user: User = Depends(current_user), db: Session = Depends(db_session)):
    runs = db.scalars(
        select(AgentRun).where(AgentRun.user_id == user.id).order_by(AgentRun.created_at.desc())
    ).all()
    return [agent_run_data(r) for r in runs]


@app.post("/api/v1/agent-runs/{run_id}/retry")
async def retry_agent_run(
    run_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    run = db.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == user.id))
    if not run:
        raise HTTPException(404, "Agent run not found")
    meta = run.metadata_json or {}
    if run.run_type == "job_discovery" and meta.get("provider") and meta.get("board"):
        result = await _run_discovery(DiscoverRequest(provider=meta["provider"], board=meta["board"]), user, db)
        return {"retried": True, "run_type": run.run_type, "result": result}
    if run.run_type == "matching" and meta.get("job_id"):
        result = await _run_matching(meta["job_id"], user, db)
        return {"retried": True, "run_type": run.run_type, "result": result}
    raise HTTPException(422, "This agent run cannot be safely retried")
