from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .ai import build_cover_letter_markdown
from .database import db_session
from .matching import deterministic_match
from .models import (
    Application,
    CandidateFact,
    CandidateProfile,
    Company,
    CoverLetter,
    DismissedJob,
    Job,
    JobMatch,
    SavedJob,
    SavedSearch,
    User,
)
from .security import current_user

router = APIRouter(prefix="/api/v1", tags=["product"])


class DismissInput(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class SavedSearchInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    query: dict = Field(default_factory=dict)
    alert_enabled: bool = False


class CoverLetterPatchInput(BaseModel):
    content_markdown: str | None = Field(default=None, min_length=1, max_length=30000)
    approved: bool | None = None


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _profile_for(db: Session, user_id: str) -> CandidateProfile:
    p = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if not p:
        p = CandidateProfile(user_id=user_id)
        db.add(p)
        db.flush()
    return p


@router.post("/jobs/{job_id}/dismiss", status_code=201)
def dismiss_job(
    job_id: str,
    payload: DismissInput | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Job not found")
    existing = db.scalar(
        select(DismissedJob).where(DismissedJob.user_id == user.id, DismissedJob.job_id == job_id)
    )
    if not existing:
        db.add(
            DismissedJob(
                user_id=user.id,
                job_id=job_id,
                reason=payload.reason if payload else None,
            )
        )
        db.commit()
    return {"dismissed": True}


@router.delete("/jobs/{job_id}/dismiss")
def undismiss_job(
    job_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    existing = db.scalar(
        select(DismissedJob).where(DismissedJob.user_id == user.id, DismissedJob.job_id == job_id)
    )
    if existing:
        db.delete(existing)
        db.commit()
    return {"dismissed": False}


@router.get("/curated")
def curated_shortlist(
    limit: int = Query(default=15, ge=1, le=50),
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    """Return a daily prioritized shortlist ranked deterministically against approved facts."""
    p = _profile_for(db, user.id)
    facts = db.scalars(select(CandidateFact).where(CandidateFact.profile_id == p.id)).all()
    saved_ids = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user.id)))
    dismissed_ids = set(db.scalars(select(DismissedJob.job_id).where(DismissedJob.user_id == user.id)))
    applied_ids = set(db.scalars(select(Application.job_id).where(Application.user_id == user.id)))

    stmt = (
        select(Job, Company.name)
        .outerjoin(Company, Job.company_id == Company.id)
        .where(Job.is_active.is_(True))
        .order_by(Job.posted_at.desc().nulls_last(), Job.last_seen_at.desc())
        .limit(100)
    )
    rows = db.execute(stmt).all()

    scored_items: list[dict] = []
    for job, company_name in rows:
        if job.id in dismissed_ids:
            continue
        match = deterministic_match(job, facts)
        scored_items.append(
            {
                "job_id": job.id,
                "title": job.title,
                "company": company_name or "Unknown company",
                "location": job.location_normalized or job.location,
                "work_mode": job.work_mode,
                "provider": job.provider,
                "source_url": job.source_url,
                "apply_url": job.apply_url or job.source_url,
                "posted_at": job.posted_at,
                "date_confidence": job.date_confidence,
                "saved": job.id in saved_ids,
                "applied": job.id in applied_ids,
                "score": match["score"],
                "required_coverage": match["required_coverage"],
                "preferred_coverage": match["preferred_coverage"],
                "missing_terms": match["missing_terms"],
                "explanation": match["explanation"],
            }
        )

    scored_items.sort(key=lambda x: (x["score"], x["posted_at"].timestamp() if x["posted_at"] else 0.0), reverse=True)
    return scored_items[:limit]


@router.get("/saved-searches")
def list_saved_searches(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(SavedSearch).where(SavedSearch.user_id == user.id).order_by(SavedSearch.created_at.desc())
    ).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "query": s.query_json or {},
            "alert_enabled": s.alert_enabled,
            "last_run_at": s.last_run_at,
            "created_at": s.created_at,
        }
        for s in rows
    ]


@router.post("/saved-searches", status_code=201)
def create_saved_search(
    payload: SavedSearchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    item = SavedSearch(
        user_id=user.id,
        name=payload.name.strip(),
        query_json=payload.query,
        alert_enabled=payload.alert_enabled,
        last_run_at=_utc_now(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "query": item.query_json or {},
        "alert_enabled": item.alert_enabled,
        "last_run_at": item.last_run_at,
        "created_at": item.created_at,
    }


@router.delete("/saved-searches/{search_id}", status_code=204)
def delete_saved_search(
    search_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    item = db.scalar(
        select(SavedSearch).where(SavedSearch.id == search_id, SavedSearch.user_id == user.id)
    )
    if not item:
        raise HTTPException(404, "Saved search not found")
    db.delete(item)
    db.commit()


def _cover_letter_data(cl: CoverLetter) -> dict:
    return {
        "id": cl.id,
        "job_id": cl.job_id,
        "profile_version": cl.profile_version,
        "content_markdown": cl.content_markdown,
        "source_fact_ids": cl.source_fact_ids or [],
        "approved": cl.approved,
        "created_at": cl.created_at,
        "updated_at": cl.updated_at,
    }


@router.get("/cover-letters")
def list_cover_letters(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(CoverLetter).where(CoverLetter.user_id == user.id).order_by(CoverLetter.created_at.desc())
    ).all()
    return [_cover_letter_data(c) for c in rows]


@router.post("/jobs/{job_id}/cover-letter", status_code=201)
def create_cover_letter(
    job_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    row = db.execute(
        select(Job, Company.name).outerjoin(Company, Job.company_id == Company.id).where(Job.id == job_id)
    ).first()
    if not row:
        raise HTTPException(404, "Job not found")
    job, company_name = row
    p = _profile_for(db, user.id)
    approved_facts = [f for f in p.facts if f.approved]
    if not approved_facts:
        raise HTTPException(422, "Approve at least one candidate fact before generating a cover letter")

    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job_id))
    missing = (match.metadata_json or {}).get("missing_terms", []) if match else []
    content = build_cover_letter_markdown(
        p, approved_facts, job, company_name or "Hiring Team", missing
    )
    cl = CoverLetter(
        user_id=user.id,
        job_id=job_id,
        profile_version=p.version,
        content_markdown=content,
        source_fact_ids=[f.id for f in approved_facts[:4]],
        approved=False,
    )
    db.add(cl)
    db.commit()
    db.refresh(cl)
    return _cover_letter_data(cl)


@router.patch("/cover-letters/{cover_letter_id}")
def update_cover_letter(
    cover_letter_id: str,
    payload: CoverLetterPatchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    cl = db.scalar(
        select(CoverLetter).where(CoverLetter.id == cover_letter_id, CoverLetter.user_id == user.id)
    )
    if not cl:
        raise HTTPException(404, "Cover letter not found")
    if payload.content_markdown is not None:
        cl.content_markdown = payload.content_markdown.strip()
        cl.approved = False
    if payload.approved is not None:
        cl.approved = payload.approved
    cl.updated_at = _utc_now()
    db.commit()
    db.refresh(cl)
    return _cover_letter_data(cl)


@router.get("/analytics/overview")
def overview_analytics(user: User = Depends(current_user), db: Session = Depends(db_session)):
    now = _utc_now()
    total_jobs = db.scalar(select(func.count(Job.id))) or 0
    new_jobs_7d = (
        db.scalar(
            select(func.count(Job.id)).where(
                Job.posted_at.is_not(None), Job.posted_at >= now - timedelta(days=7)
            )
        )
        or 0
    )
    saved_count = db.scalar(select(func.count(SavedJob.id)).where(SavedJob.user_id == user.id)) or 0
    dismissed_count = (
        db.scalar(select(func.count(DismissedJob.id)).where(DismissedJob.user_id == user.id)) or 0
    )

    apps = db.execute(
        select(Application, Job.title, Company.name)
        .outerjoin(Job, Application.job_id == Job.id)
        .outerjoin(Company, Job.company_id == Company.id)
        .where(Application.user_id == user.id)
        .order_by(Application.created_at.desc())
    ).all()

    breakdown: dict[str, int] = {}
    follow_ups: list[dict] = []
    submitted_count = 0
    interviews_count = 0
    offers_count = 0

    for app_row, job_title, company_name in apps:
        breakdown[app_row.status] = breakdown.get(app_row.status, 0) + 1
        if app_row.submitted_at is not None or app_row.status in {
            "Applied",
            "Submitted",
            "Assessment",
            "Interview",
            "Offer",
        }:
            submitted_count += 1
        if app_row.status == "Interview":
            interviews_count += 1
        if app_row.status == "Offer":
            offers_count += 1
        if app_row.next_action or app_row.follow_up_at:
            follow_ups.append(
                {
                    "application_id": app_row.id,
                    "job_title": job_title or "Role",
                    "company": company_name or "Company",
                    "status": app_row.status,
                    "next_action": app_row.next_action,
                    "follow_up_at": app_row.follow_up_at,
                }
            )

    return {
        "total_jobs_discovered": total_jobs,
        "new_jobs_7d": new_jobs_7d,
        "saved_jobs_count": saved_count,
        "dismissed_jobs_count": dismissed_count,
        "applications_prepared": len(apps),
        "applications_submitted": submitted_count,
        "interviews_count": interviews_count,
        "offers_count": offers_count,
        "pipeline_breakdown": breakdown,
        "upcoming_follow_ups": follow_ups,
    }
