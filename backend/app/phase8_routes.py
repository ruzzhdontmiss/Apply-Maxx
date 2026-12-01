from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .ai import call_llm_json, record_llm_usage, resolve_task_route
from .config import settings
from .database import db_session
from .models import ApprovalRequest, AuditEvent, Company, LLMUsageLog, TargetCompany, User, WorkflowRun
from .orchestration import (
    cancel_workflow_run,
    decide_approval_request,
    run_discovery_agent,
    run_research_agent,
    run_scheduled_discovery,
    start_job_pipeline_workflow,
    sync_source_registry,
)
from .providers import SOURCE_CATALOG
from .security import current_user

router = APIRouter(prefix="/api/v1", tags=["orchestration"])


class TargetCompanyCreateInput(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    website: HttpUrl | None = None
    careers_url: HttpUrl | None = None
    ats_provider: str | None = Field(default=None, max_length=40)
    ats_board: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.-]+$")
    priority: int = Field(default=2, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=5000)


class TargetCompanyPatchInput(BaseModel):
    priority: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=5000)
    ats_provider: str | None = Field(default=None, max_length=40)
    ats_board: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.-]+$")


class PipelineStartInput(BaseModel):
    job_id: str
    idempotency_key: str | None = Field(default=None, max_length=255)


class ApprovalDecisionInput(BaseModel):
    decision: str
    note: str | None = Field(default=None, max_length=2000)


def target_company_data(tc: TargetCompany) -> dict:
    return {
        "id": tc.id,
        "company_id": tc.company_id,
        "name": tc.name,
        "website": tc.website,
        "careers_url": tc.careers_url,
        "ats_provider": tc.ats_provider,
        "ats_board": tc.ats_board,
        "starred": tc.starred,
        "priority": tc.priority,
        "notes": tc.notes,
        "research_summary": tc.research_summary,
        "research_sources": tc.research_sources or [],
        "researched_at": tc.researched_at,
        "created_at": tc.created_at,
    }


def workflow_data(wf: WorkflowRun) -> dict:
    return {
        "id": wf.id,
        "workflow_type": wf.workflow_type,
        "idempotency_key": wf.idempotency_key,
        "status": wf.status,
        "current_stage": wf.current_stage,
        "input": wf.input_json or {},
        "result": wf.result_json or {},
        "error_message": wf.error_message,
        "created_at": wf.created_at,
        "updated_at": wf.updated_at,
        "completed_at": wf.completed_at,
        "steps": [
            {
                "id": s.id,
                "agent_name": s.agent_name,
                "stage": s.stage,
                "status": s.status,
                "attempt": s.attempt,
                "summary": s.summary,
                "error_message": s.error_message,
                "started_at": s.started_at,
                "completed_at": s.completed_at,
            }
            for s in wf.steps
        ],
    }


def approval_data(a: ApprovalRequest) -> dict:
    return {
        "id": a.id,
        "workflow_id": a.workflow_id,
        "action_type": a.action_type,
        "resource_id": a.resource_id,
        "artifact_version": a.artifact_version,
        "payload_hash": a.payload_hash,
        "proposed_action": a.proposed_action,
        "supporting_evidence": a.supporting_evidence or [],
        "status": a.status,
        "decision_note": a.decision_note,
        "decided_at": a.decided_at,
        "created_at": a.created_at,
    }


# --- Target Companies ---


@router.get("/companies")
def list_target_companies(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(TargetCompany)
        .where(TargetCompany.user_id == user.id)
        .order_by(TargetCompany.starred.desc(), TargetCompany.priority.asc(), TargetCompany.created_at.desc())
    ).all()
    return [target_company_data(c) for c in rows]


@router.post("/companies", status_code=201)
def create_target_company(
    payload: TargetCompanyCreateInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    name = payload.name.strip()
    if db.scalar(select(TargetCompany).where(TargetCompany.user_id == user.id, TargetCompany.name == name)):
        raise HTTPException(409, "Target company already exists")
    company = db.scalar(select(Company).where(Company.name == name))
    tc = TargetCompany(
        user_id=user.id,
        company_id=company.id if company else None,
        name=name,
        website=str(payload.website) if payload.website else None,
        careers_url=str(payload.careers_url) if payload.careers_url else None,
        ats_provider=payload.ats_provider,
        ats_board=payload.ats_board,
        priority=payload.priority,
        notes=payload.notes,
    )
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return target_company_data(tc)


@router.patch("/companies/{company_id}")
def update_target_company(
    company_id: str,
    payload: TargetCompanyPatchInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == company_id, TargetCompany.user_id == user.id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")
    if payload.priority is not None:
        tc.priority = payload.priority
    if payload.notes is not None:
        tc.notes = payload.notes
    if payload.ats_provider is not None:
        tc.ats_provider = payload.ats_provider
    if payload.ats_board is not None:
        tc.ats_board = payload.ats_board
    db.commit()
    db.refresh(tc)
    return target_company_data(tc)


@router.delete("/companies/{company_id}", status_code=204)
def delete_target_company(
    company_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == company_id, TargetCompany.user_id == user.id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")
    db.delete(tc)
    db.commit()


@router.post("/companies/{company_id}/star")
def star_company(company_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == company_id, TargetCompany.user_id == user.id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")
    tc.starred = True
    db.commit()
    db.refresh(tc)
    return target_company_data(tc)


@router.delete("/companies/{company_id}/star")
def unstar_company(company_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == company_id, TargetCompany.user_id == user.id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")
    tc.starred = False
    db.commit()
    db.refresh(tc)
    return target_company_data(tc)


@router.post("/companies/{company_id}/research")
def research_target_company(
    company_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    tc = run_research_agent(db, user.id, company_id)
    return target_company_data(tc)


@router.post("/companies/{company_id}/discover")
async def discover_for_target_company(
    company_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == company_id, TargetCompany.user_id == user.id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")
    if not (tc.ats_provider and tc.ats_board):
        raise HTTPException(422, "Configure ats_provider and ats_board on the target company first")
    return await run_discovery_agent(db, user.id, tc.ats_provider, tc.ats_board)


# --- Orchestrated Workflows & Approvals ---


@router.get("/workflows")
def list_workflows(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(WorkflowRun).where(WorkflowRun.user_id == user.id).order_by(WorkflowRun.created_at.desc())
    ).all()
    return [workflow_data(w) for w in rows]


@router.post("/workflows/job-pipeline", status_code=201)
async def start_pipeline(
    payload: PipelineStartInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    key = payload.idempotency_key or f"job_pipeline:{payload.job_id}"
    wf = await start_job_pipeline_workflow(db, user.id, payload.job_id, key)
    return workflow_data(wf)


@router.post("/workflows/scheduled-discovery", status_code=201)
async def trigger_scheduled_discovery(
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    wf = await run_scheduled_discovery(db, user.id)
    return workflow_data(wf)


@router.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    wf = db.scalar(
        select(WorkflowRun).where(WorkflowRun.id == workflow_id, WorkflowRun.user_id == user.id)
    )
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return workflow_data(wf)


@router.post("/workflows/{workflow_id}/cancel")
def cancel_workflow(workflow_id: str, user: User = Depends(current_user), db: Session = Depends(db_session)):
    wf = cancel_workflow_run(db, user.id, workflow_id)
    return workflow_data(wf)


@router.post("/workflows/{workflow_id}/retry")
async def retry_workflow(
    workflow_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    wf = db.scalar(
        select(WorkflowRun).where(WorkflowRun.id == workflow_id, WorkflowRun.user_id == user.id)
    )
    if not wf:
        raise HTTPException(404, "Workflow not found")
    if wf.status != "failed":
        raise HTTPException(422, "Only failed workflows can be retried")
    job_id = (wf.input_json or {}).get("job_id")
    if not job_id:
        raise HTTPException(422, "Workflow has no job_id to retry")
    retried = await start_job_pipeline_workflow(
        db, user.id, job_id, idempotency_key=f"{wf.idempotency_key}:retry:{wf.id[:8]}"
    )
    return workflow_data(retried)


@router.get("/approvals")
def list_approvals(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(ApprovalRequest)
        .where(ApprovalRequest.user_id == user.id)
        .order_by(ApprovalRequest.created_at.desc())
    ).all()
    return [approval_data(a) for a in rows]


@router.post("/approvals/{approval_id}/decision")
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionInput,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    req = decide_approval_request(db, user.id, approval_id, payload.decision, payload.note)
    return approval_data(req)


@router.get("/audit-events")
def list_audit_events(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(AuditEvent).where(AuditEvent.user_id == user.id).order_by(AuditEvent.created_at.desc()).limit(100)
    ).all()
    return [
        {
            "id": e.id,
            "actor": e.actor,
            "action": e.action,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "metadata": e.metadata_json or {},
            "created_at": e.created_at,
        }
        for e in rows
    ]


@router.get("/sources")
def list_sources(user: User = Depends(current_user), db: Session = Depends(db_session)):
    states = sync_source_registry(db)
    catalog_by_id = {c["provider"]: c for c in SOURCE_CATALOG}
    return [
        {
            "provider": s.provider,
            "display_name": s.display_name,
            "category": s.category,
            "enabled": s.enabled,
            "auth_status": s.auth_status,
            "integration_method": s.integration_method,
            "last_sync_at": s.last_sync_at,
            "last_error": s.last_error,
            "jobs_imported": s.jobs_imported,
            "health": s.health,
            "requires_board": catalog_by_id.get(s.provider, {}).get("requires_board", False),
            "docs": catalog_by_id.get(s.provider, {}).get("docs"),
        }
        for s in states
    ]


@router.get("/llm/status")
def llm_status(user: User = Depends(current_user), db: Session = Depends(db_session)):
    cfg = settings()
    provider, key, model = resolve_task_route("extraction")
    now = datetime.now(UTC)
    daily_spend = float(
        db.scalar(
            select(func.coalesce(func.sum(LLMUsageLog.estimated_cost_usd), 0.0)).where(
                LLMUsageLog.user_id == user.id,
                LLMUsageLog.created_at >= now - timedelta(days=1),
            )
        )
        or 0.0
    )
    monthly_spend = float(
        db.scalar(
            select(func.coalesce(func.sum(LLMUsageLog.estimated_cost_usd), 0.0)).where(
                LLMUsageLog.user_id == user.id,
                LLMUsageLog.created_at >= now - timedelta(days=30),
            )
        )
        or 0.0
    )
    last_ok = db.scalar(
        select(LLMUsageLog.created_at)
        .where(LLMUsageLog.user_id == user.id, LLMUsageLog.status == "completed")
        .order_by(LLMUsageLog.created_at.desc())
        .limit(1)
    )
    return {
        "configured": bool(provider and key and model),
        "provider": provider or cfg.ai_provider,
        "model": model or cfg.ai_model,
        "timeout_seconds": cfg.ai_timeout_seconds,
        "max_retries": cfg.ai_max_retries,
        "max_output_tokens": cfg.ai_max_output_tokens,
        "fallback_mode": "deterministic-extractor-v1",
        "daily_budget_usd": cfg.ai_daily_budget_usd,
        "monthly_budget_usd": cfg.ai_monthly_budget_usd,
        "daily_spend_usd": round(daily_spend, 6),
        "monthly_spend_usd": round(monthly_spend, 6),
        "last_success_at": last_ok,
    }


@router.get("/llm/usage")
def llm_usage(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(LLMUsageLog)
        .where(LLMUsageLog.user_id == user.id)
        .order_by(LLMUsageLog.created_at.desc())
        .limit(50)
    ).all()
    return [
        {
            "id": r.id,
            "task_type": r.task_type,
            "provider": r.provider,
            "model": r.model,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "estimated_cost_usd": r.estimated_cost_usd,
            "latency_ms": r.latency_ms,
            "status": r.status,
            "error_type": r.error_type,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/llm/health-check")
async def llm_health_check(user: User = Depends(current_user), db: Session = Depends(db_session)):
    provider, key, model = resolve_task_route("extraction")
    if not (provider and key and model):
        return {"available": False, "provider": None, "model": None, "reason": "No API key configured"}
    try:
        res = await call_llm_json(
            'Return {"ok": true}',
            task_type="extraction",
            system_prompt='Return ONLY valid JSON: {"ok": true}',
        )
        record_llm_usage(
            db,
            user_id=user.id,
            workflow_id=None,
            task_type="health_check",
            provider=res.provider,
            model=res.model,
            input_tokens=res.input_tokens,
            output_tokens=res.output_tokens,
            latency_ms=res.latency_ms,
            status="completed",
        )
        db.commit()
        return {
            "available": True,
            "provider": res.provider,
            "model": res.model,
            "latency_ms": res.latency_ms,
        }
    except RuntimeError as exc:
        return {"available": False, "provider": provider, "model": model, "reason": str(exc)}
