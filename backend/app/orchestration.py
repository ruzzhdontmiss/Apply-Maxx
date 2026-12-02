import hashlib
import json
from datetime import UTC, datetime, timedelta

import httpx
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .ai import build_outreach_draft, build_tailored_resume_markdown, extract_job_requirements
from .config import settings
from .matching import deterministic_match
from .models import (
    AgentRun,
    Application,
    ApplicationEvent,
    ApprovalRequest,
    AuditEvent,
    CandidateProfile,
    Company,
    Job,
    JobMatch,
    JobSourceState,
    OutreachContact,
    OutreachDraft,
    ResumeArtifact,
    TargetCompany,
    WorkflowRun,
    WorkflowStep,
)
from .pdf_export import render_resume_pdf
from .providers import PROVIDERS, SOURCE_CATALOG, ProviderError
from .storage import put_private_bytes


def utc_now() -> datetime:
    return datetime.now(UTC)


def compute_payload_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_audit(
    db: Session,
    user_id: str,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    metadata: dict | None = None,
) -> AuditEvent:
    ev = AuditEvent(
        user_id=user_id,
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        metadata_json=metadata or {},
    )
    db.add(ev)
    return ev


def check_daily_cap(db: Session, user_id: str, action_type: str) -> None:
    cfg = settings()
    if action_type == "application_submit":
        if not cfg.live_application_submission:
            raise HTTPException(403, "Live application submission is disabled by policy")
        cap = cfg.application_daily_cap
    elif action_type == "outreach_send":
        if not cfg.live_email_sending:
            raise HTTPException(403, "Live email sending is disabled by policy")
        cap = cfg.email_daily_cap
    else:
        return

    since = utc_now() - timedelta(days=1)
    used = (
        db.scalar(
            select(func.count(AuditEvent.id)).where(
                AuditEvent.user_id == user_id,
                AuditEvent.action == action_type,
                AuditEvent.created_at >= since,
            )
        )
        or 0
    )
    if used >= cap:
        raise HTTPException(429, f"Daily cap ({cap}) reached for {action_type}")


def invalidate_stale_approvals(
    db: Session, user_id: str, resource_id: str, current_hash: str
) -> int:
    rows = db.scalars(
        select(ApprovalRequest).where(
            ApprovalRequest.user_id == user_id,
            ApprovalRequest.resource_id == resource_id,
            ApprovalRequest.status.in_(["pending", "approved"]),
            ApprovalRequest.payload_hash != current_hash,
        )
    ).all()
    for row in rows:
        row.status = "invalidated"
        row.decision_note = "Invalidated because the underlying artifact or draft changed."
        row.decided_at = utc_now()
    return len(rows)


def _profile_for(db: Session, user_id: str) -> CandidateProfile:
    p = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if not p:
        p = CandidateProfile(user_id=user_id)
        db.add(p)
        db.flush()
    return p


def _log_step(
    db: Session,
    workflow_id: str,
    user_id: str,
    agent_name: str,
    stage: str,
    status: str,
    summary: str,
    attempt: int = 1,
    error_message: str | None = None,
) -> WorkflowStep:
    step = WorkflowStep(
        workflow_id=workflow_id,
        user_id=user_id,
        agent_name=agent_name,
        stage=stage,
        status=status,
        attempt=attempt,
        summary=summary,
        error_message=error_message,
        completed_at=utc_now() if status in {"completed", "failed", "cancelled"} else None,
    )
    db.add(step)
    return step


def sync_source_registry(db: Session) -> list[JobSourceState]:
    states: list[JobSourceState] = []
    for entry in SOURCE_CATALOG:
        prov_name = entry["provider"]
        prov = PROVIDERS.get(prov_name)
        if prov is None:
            auth_status = "awaiting_authorization"
            enabled = False
            default_health = "awaiting_auth"
        elif prov.is_configured():
            auth_status = "configured" if entry["auth_status"] == "credential_gated" else "public_api"
            enabled = True
            default_health = "healthy"
        else:
            auth_status = "awaiting_credentials"
            enabled = False
            default_health = "awaiting_auth"

        row = db.get(JobSourceState, prov_name)
        if not row:
            row = JobSourceState(
                provider=prov_name,
                display_name=entry["display_name"],
                category=entry["category"],
                enabled=enabled,
                auth_status=auth_status,
                integration_method=entry["integration_method"],
                health=default_health,
            )
            db.add(row)
        else:
            row.display_name = entry["display_name"]
            row.category = entry["category"]
            row.enabled = enabled
            row.auth_status = auth_status
            row.integration_method = entry["integration_method"]
            if row.health == "unknown" or not enabled:
                row.health = default_health
        states.append(row)
    db.commit()
    return states


async def run_discovery_agent(db: Session, user_id: str, provider_name: str, board: str = "") -> dict:
    provider = PROVIDERS.get(provider_name)
    if not provider:
        raise HTTPException(403, f"Provider '{provider_name}' is awaiting authorization or unsupported")
    is_configured = getattr(provider, "is_configured", None)
    if callable(is_configured) and not is_configured():
        raise HTTPException(422, f"Provider '{provider_name}' requires API credentials")

    started_at = utc_now()
    src_state = db.get(JobSourceState, provider_name)
    try:
        normalized = await provider.fetch(board)
    except (httpx.HTTPError, ProviderError, ValueError) as exc:
        if src_state:
            src_state.last_error = f"{type(exc).__name__}: {exc}"
            src_state.health = "degraded"
        db.add(
            AgentRun(
                user_id=user_id,
                run_type="job_discovery",
                status="failed",
                summary=f"Discovery failed for {provider_name}:{board or 'all'}.",
                error_message=f"Provider request failed ({type(exc).__name__}).",
                metadata_json={"provider": provider_name, "board": board},
                created_at=started_at,
                completed_at=utc_now(),
            )
        )
        db.commit()
        raise HTTPException(502, "Provider request failed")

    created = 0
    job_ids: list[str] = []
    for item in normalized:
        company = db.scalar(select(Company).where(Company.name == item.company)) or Company(name=item.company)
        db.add(company)
        db.flush()

        # 3-tier deduplication: (provider, external_id) -> source_url -> fingerprint
        job = db.scalar(
            select(Job).where(Job.provider == item.provider, Job.external_id == item.external_id)
        )
        if not job:
            job = db.scalar(select(Job).where(Job.source_url == item.source_url))
        if not job and item.fingerprint:
            job = db.scalar(select(Job).where(Job.fingerprint == item.fingerprint))

        if not job:
            job = Job(
                provider=item.provider,
                external_id=item.external_id,
                company_id=company.id,
                title=item.title,
                location=item.location,
                location_normalized=item.location_normalized,
                employment_type=item.employment_type,
                workplace_type=item.workplace_type,
                work_mode=item.work_mode,
                experience_min=item.experience_min,
                experience_max=item.experience_max,
                salary_min=item.salary_min,
                salary_max=item.salary_max,
                salary_currency=item.salary_currency,
                posted_at=item.posted_at,
                first_seen_at=utc_now(),
                last_seen_at=utc_now(),
                date_confidence=item.date_confidence,
                date_source=item.date_source,
                source_url=item.source_url,
                apply_url=item.apply_url,
                description=item.description,
                description_hash=item.description_hash,
                fingerprint=item.fingerprint,
            )
            db.add(job)
            db.flush()
            created += 1
        else:
            job.title = item.title
            job.description = item.description
            job.location = item.location
            job.location_normalized = item.location_normalized
            job.employment_type = item.employment_type
            job.workplace_type = item.workplace_type
            job.work_mode = item.work_mode
            job.experience_min = item.experience_min
            job.experience_max = item.experience_max
            job.salary_min = item.salary_min
            job.salary_max = item.salary_max
            job.salary_currency = item.salary_currency
            if item.posted_at is not None:
                job.posted_at = item.posted_at
                job.date_confidence = item.date_confidence
                job.date_source = item.date_source
            job.apply_url = item.apply_url
            job.description_hash = item.description_hash
            job.fingerprint = item.fingerprint
            job.last_seen_at = utc_now()
        job_ids.append(job.id)

    if src_state:
        src_state.last_sync_at = utc_now()
        src_state.last_error = None
        src_state.jobs_imported = (src_state.jobs_imported or 0) + created
        src_state.health = "healthy"

    db.add(
        AgentRun(
            user_id=user_id,
            run_type="job_discovery",
            status="completed",
            summary=f"{provider_name}:{board or 'all'} returned {len(normalized)} listing(s) ({created} new).",
            metadata_json={"provider": provider_name, "board": board},
            created_at=started_at,
            completed_at=utc_now(),
        )
    )
    db.commit()
    return {"found": len(normalized), "created": created, "job_ids": job_ids}


def run_research_agent(db: Session, user_id: str, target_company_id: str) -> TargetCompany:
    tc = db.scalar(
        select(TargetCompany).where(TargetCompany.id == target_company_id, TargetCompany.user_id == user_id)
    )
    if not tc:
        raise HTTPException(404, "Target company not found")

    sources: list[dict] = []
    now_iso = utc_now().isoformat()
    if tc.website:
        sources.append({"url": tc.website, "label": "Company website", "captured_at": now_iso})
    if tc.careers_url:
        sources.append({"url": tc.careers_url, "label": "Careers page", "captured_at": now_iso})
    if tc.ats_provider and tc.ats_board:
        sources.append(
            {
                "url": f"ats://{tc.ats_provider}/{tc.ats_board}",
                "label": f"{tc.ats_provider} public board",
                "captured_at": now_iso,
            }
        )

    company_jobs = 0
    if tc.company_id:
        company_jobs = db.scalar(select(func.count(Job.id)).where(Job.company_id == tc.company_id)) or 0

    tc.research_sources = sources
    tc.researched_at = utc_now()
    tc.research_summary = (
        f"Tracked target company {tc.name} (priority {tc.priority}). "
        f"{company_jobs} discovered job(s) linked in database. "
        f"Sources recorded: {len(sources)}."
    )
    db.add(
        AgentRun(
            user_id=user_id,
            run_type="company_research",
            status="completed",
            summary=tc.research_summary,
            metadata_json={"target_company_id": tc.id},
            completed_at=utc_now(),
        )
    )
    record_audit(db, user_id, "research_agent", "company_researched", "target_company", tc.id)
    db.commit()
    db.refresh(tc)
    return tc


async def run_qualification_and_matching_agent(db: Session, user_id: str, job_id: str) -> dict:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    p = _profile_for(db, user_id)
    extracted, model_used = await extract_job_requirements(job, db=db, user_id=user_id)
    result = deterministic_match(job, p.facts, extracted=extracted, model_used=model_used)
    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id == job_id))
    meta = {
        "missing_terms": result["missing_terms"],
        "preferred_coverage": result["preferred_coverage"],
        "policy_version": result["policy_version"],
        "model_version": result["model_version"],
        "extracted_requirements": extracted.model_dump(),
    }
    if not match:
        match = JobMatch(
            user_id=user_id,
            job_id=job_id,
            score=result["score"],
            required_coverage=result["required_coverage"],
            explanation=result["explanation"],
            evidence_fact_ids=result["evidence_fact_ids"],
            metadata_json=meta,
        )
        db.add(match)
    else:
        match.score = result["score"]
        match.required_coverage = result["required_coverage"]
        match.explanation = result["explanation"]
        match.evidence_fact_ids = result["evidence_fact_ids"]
        match.metadata_json = meta
    db.commit()
    return result


def run_resume_agent(db: Session, user_id: str, job_id: str) -> ResumeArtifact:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    p = _profile_for(db, user_id)
    approved_facts = [f for f in p.facts if f.approved]
    if not approved_facts:
        raise HTTPException(422, "Approve at least one candidate fact before running Resume Agent")

    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id == job_id))
    missing_terms = (match.metadata_json or {}).get("missing_terms", []) if match else []
    md, warnings = build_tailored_resume_markdown(p, approved_facts, job, missing_terms)

    latest_ver = db.scalar(
        select(func.max(ResumeArtifact.version)).where(
            ResumeArtifact.user_id == user_id, ResumeArtifact.job_id == job_id
        )
    )
    next_ver = (latest_ver or 0) + 1
    title = f"{job.title} — Tailored Resume v{next_ver}"
    pdf_bytes = render_resume_pdf(title, md)
    object_key: str | None = f"artifacts/{user_id}/{job_id}/v{next_ver}.pdf"
    try:
        put_private_bytes(object_key, pdf_bytes, "application/pdf")
    except (RuntimeError, BotoCoreError, ClientError):
        object_key = None

    art = ResumeArtifact(
        user_id=user_id,
        job_id=job_id,
        profile_version=p.version,
        version=next_ver,
        title=title,
        content_markdown=md,
        source_fact_ids=[f.id for f in approved_facts],
        missing_warnings=warnings,
        object_key=object_key,
    )
    db.add(art)
    db.commit()
    db.refresh(art)
    return art


def run_outreach_agent(
    db: Session,
    user_id: str,
    contact_id: str,
    job_id: str | None,
    template_type: str = "recruiter",
    workflow_id: str | None = None,
) -> tuple[OutreachDraft, ApprovalRequest]:
    contact = db.scalar(
        select(OutreachContact).where(OutreachContact.id == contact_id, OutreachContact.user_id == user_id)
    )
    if not contact:
        raise HTTPException(404, "Outreach contact not found")
    job = db.get(Job, job_id) if job_id else None
    p = _profile_for(db, user_id)
    approved_facts = [f for f in p.facts if f.approved]
    subject, body = build_outreach_draft(
        template_type=template_type,
        contact_name=contact.name,
        contact_role=contact.role,
        company=contact.company,
        profile=p,
        approved_facts=approved_facts,
        job=job,
    )
    draft = OutreachDraft(
        user_id=user_id,
        contact_id=contact.id,
        job_id=job.id if job else None,
        template_type=template_type,
        subject=subject,
        body=body,
        source_fact_ids=[f.id for f in approved_facts[:2]],
        status="draft",
    )
    db.add(draft)
    db.flush()

    payload_hash = compute_payload_hash(
        {
            "action_type": "outreach_send",
            "resource_id": draft.id,
            "subject": draft.subject,
            "body": draft.body,
            "source_fact_ids": draft.source_fact_ids,
        }
    )
    approval = ApprovalRequest(
        user_id=user_id,
        workflow_id=workflow_id,
        action_type="outreach_send",
        resource_id=draft.id,
        artifact_version=1,
        payload_hash=payload_hash,
        proposed_action=f"Approve outreach draft to {contact.name} ({contact.company}) — send remains disabled",
        supporting_evidence=[f.value for f in approved_facts[:2]],
        status="pending",
    )
    db.add(approval)
    db.commit()
    db.refresh(draft)
    db.refresh(approval)
    return draft, approval


def run_application_agent(
    db: Session,
    user_id: str,
    job_id: str,
    workflow_id: str | None = None,
    artifact_id: str | None = None,
) -> tuple[Application, ApprovalRequest]:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    app_row = db.scalar(select(Application).where(Application.user_id == user_id, Application.job_id == job_id))
    if not app_row:
        app_row = Application(
            user_id=user_id,
            job_id=job_id,
            status="Awaiting Approval",
            notes="Prepared by Application Agent; human approval required.",
        )
        db.add(app_row)
        db.flush()
        db.add(
            ApplicationEvent(
                application_id=app_row.id,
                user_id=user_id,
                event_type="created",
                to_status="Awaiting Approval",
                note="Application Agent created preparation record and requested human approval.",
            )
        )
    else:
        prev = app_row.status
        app_row.status = "Awaiting Approval"
        if prev != "Awaiting Approval":
            db.add(
                ApplicationEvent(
                    application_id=app_row.id,
                    user_id=user_id,
                    event_type="status_changed",
                    from_status=prev,
                    to_status="Awaiting Approval",
                    note="Application Agent requested human approval.",
                )
            )

    match = db.scalar(select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id == job_id))
    missing = (match.metadata_json or {}).get("missing_terms", []) if match else []
    evidence = (match.evidence_fact_ids or []) if match else []
    art_ver = 1
    if artifact_id:
        art = db.get(ResumeArtifact, artifact_id)
        if art:
            art_ver = art.version

    payload_hash = compute_payload_hash(
        {
            "action_type": "application_prepare",
            "resource_id": app_row.id,
            "artifact_id": artifact_id,
            "artifact_version": art_ver,
            "evidence_fact_ids": evidence,
        }
    )
    approval = ApprovalRequest(
        user_id=user_id,
        workflow_id=workflow_id,
        action_type="application_prepare",
        resource_id=app_row.id,
        artifact_version=art_ver,
        payload_hash=payload_hash,
        proposed_action=(
            f"Approve application preparation for {job.title} "
            f"(missing answers/info: {', '.join(missing) if missing else 'none'})"
        ),
        supporting_evidence=evidence,
        status="pending",
    )
    db.add(approval)
    record_audit(
        db,
        user_id,
        "application_agent",
        "approval_requested",
        "application",
        app_row.id,
        {"approval_id": approval.id, "missing_terms": missing},
    )
    db.commit()
    db.refresh(app_row)
    db.refresh(approval)
    return app_row, approval


async def start_job_pipeline_workflow(
    db: Session,
    user_id: str,
    job_id: str,
    idempotency_key: str,
) -> WorkflowRun:
    existing = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.user_id == user_id,
            WorkflowRun.idempotency_key == idempotency_key,
        )
    )
    if existing:
        return existing

    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    wf = WorkflowRun(
        user_id=user_id,
        workflow_type="job_application_pipeline",
        idempotency_key=idempotency_key,
        status="running",
        current_stage="qualification_and_matching",
        input_json={"job_id": job_id},
    )
    db.add(wf)
    db.flush()
    record_audit(db, user_id, "supervisor", "workflow_started", "workflow_run", wf.id, {"job_id": job_id})

    try:
        match_res = await run_qualification_and_matching_agent(db, user_id, job_id)
        _log_step(
            db,
            wf.id,
            user_id,
            "matching_agent",
            "qualification_and_matching",
            "completed",
            f"Score {match_res['score']}/100 ({match_res['model_version']}).",
        )

        wf.current_stage = "resume_generation"
        art = run_resume_agent(db, user_id, job_id)
        _log_step(
            db,
            wf.id,
            user_id,
            "resume_agent",
            "resume_generation",
            "completed",
            f"Generated {art.title} from {len(art.source_fact_ids)} approved fact(s).",
        )

        wf.current_stage = "approval_wait"
        app_row, approval = run_application_agent(
            db, user_id, job_id, workflow_id=wf.id, artifact_id=art.id
        )
        _log_step(
            db,
            wf.id,
            user_id,
            "application_agent",
            "approval_wait",
            "waiting",
            f"Awaiting human approval ({approval.id}).",
        )

        wf.status = "waiting_for_approval"
        wf.result_json = {
            "match_score": match_res["score"],
            "artifact_id": art.id,
            "application_id": app_row.id,
            "approval_id": approval.id,
        }
        wf.updated_at = utc_now()
        db.commit()
        db.refresh(wf)
        return wf
    except HTTPException as exc:
        wf.status = "failed"
        wf.error_message = str(exc.detail)
        wf.updated_at = utc_now()
        wf.completed_at = utc_now()
        _log_step(
            db,
            wf.id,
            user_id,
            "supervisor",
            wf.current_stage,
            "failed",
            "Workflow failed.",
            error_message=str(exc.detail),
        )
        db.commit()
        db.refresh(wf)
        return wf


def decide_approval_request(
    db: Session,
    user_id: str,
    approval_id: str,
    decision: str,
    note: str | None = None,
) -> ApprovalRequest:
    if decision not in {"approved", "rejected"}:
        raise HTTPException(422, "Decision must be 'approved' or 'rejected'")
    req = db.scalar(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_id, ApprovalRequest.user_id == user_id)
    )
    if not req:
        raise HTTPException(404, "Approval request not found")
    if req.status == "invalidated":
        raise HTTPException(409, "Approval request was invalidated because the artifact changed")
    if req.status != "pending":
        raise HTTPException(409, f"Approval request is already {req.status}")

    # Verify draft/artifact hash is still current for outreach_send
    if req.action_type == "outreach_send":
        draft = db.get(OutreachDraft, req.resource_id)
        if draft:
            current_hash = compute_payload_hash(
                {
                    "action_type": "outreach_send",
                    "resource_id": draft.id,
                    "subject": draft.subject,
                    "body": draft.body,
                    "source_fact_ids": draft.source_fact_ids,
                }
            )
            if current_hash != req.payload_hash:
                req.status = "invalidated"
                req.decision_note = "Draft was modified after approval request was created."
                req.decided_at = utc_now()
                db.commit()
                raise HTTPException(409, "Draft changed after approval request; create a new approval request")
            if decision == "approved":
                draft.status = "approved"
                draft.approved_at = utc_now()
                draft.gmail_ready = True

    req.status = decision
    req.decision_note = note
    req.decided_at = utc_now()

    if req.workflow_id:
        wf = db.get(WorkflowRun, req.workflow_id)
        if wf and wf.status == "waiting_for_approval":
            wf.status = "completed" if decision == "approved" else "cancelled"
            wf.current_stage = "completed" if decision == "approved" else "rejected_by_user"
            wf.updated_at = utc_now()
            wf.completed_at = utc_now()
            _log_step(
                db,
                wf.id,
                user_id,
                "supervisor",
                wf.current_stage,
                wf.status,
                f"Human approval decision: {decision}.",
            )

    record_audit(
        db,
        user_id,
        "candidate",
        f"approval_{decision}",
        "approval_request",
        req.id,
        {"action_type": req.action_type, "resource_id": req.resource_id},
    )
    db.commit()
    db.refresh(req)
    return req


def cancel_workflow_run(db: Session, user_id: str, workflow_id: str) -> WorkflowRun:
    wf = db.scalar(
        select(WorkflowRun).where(WorkflowRun.id == workflow_id, WorkflowRun.user_id == user_id)
    )
    if not wf:
        raise HTTPException(404, "Workflow not found")
    if wf.status in {"completed", "cancelled"}:
        return wf

    wf.status = "cancelled"
    wf.current_stage = "cancelled"
    wf.updated_at = utc_now()
    wf.completed_at = utc_now()
    pending = db.scalars(
        select(ApprovalRequest).where(
            ApprovalRequest.workflow_id == wf.id, ApprovalRequest.status == "pending"
        )
    ).all()
    for p in pending:
        p.status = "invalidated"
        p.decision_note = "Cancelled with workflow."
        p.decided_at = utc_now()

    _log_step(db, wf.id, user_id, "supervisor", "cancelled", "cancelled", "Workflow cancelled by user.")
    record_audit(db, user_id, "candidate", "workflow_cancelled", "workflow_run", wf.id)
    db.commit()
    db.refresh(wf)
    return wf


def recover_interrupted_workflows(db: Session) -> int:
    """On worker/API restart, transition any interrupted 'running' workflows to recoverable state."""
    stuck = db.scalars(select(WorkflowRun).where(WorkflowRun.status == "running")).all()
    for wf in stuck:
        wf.status = "failed"
        wf.error_message = "Interrupted by worker restart; safe to retry idempotently."
        wf.updated_at = utc_now()
        _log_step(
            db,
            wf.id,
            wf.user_id,
            "supervisor",
            wf.current_stage,
            "failed",
            "Recovered interrupted workflow after restart.",
            error_message=wf.error_message,
        )
    if stuck:
        db.commit()
    return len(stuck)


async def run_scheduled_discovery(
    db: Session,
    user_id: str,
    include_public_feeds: bool = True,
    idempotency_key: str | None = None,
) -> WorkflowRun:
    """Poll configured target companies and enabled public feeds with failure isolation."""
    key = idempotency_key or f"scheduled_discovery:{utc_now().strftime('%Y%m%d%H')}"
    existing = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.user_id == user_id,
            WorkflowRun.idempotency_key == key,
        )
    )
    if existing:
        return existing

    companies = db.scalars(
        select(TargetCompany)
        .where(
            TargetCompany.user_id == user_id,
            TargetCompany.ats_provider.is_not(None),
            TargetCompany.ats_board.is_not(None),
        )
        .order_by(TargetCompany.starred.desc(), TargetCompany.priority.asc())
    ).all()

    targets: list[tuple[str, str, str]] = [
        (tc.name, tc.ats_provider or "", tc.ats_board or "") for tc in companies
    ]
    if include_public_feeds:
        for feed in ("remotive", "remoteok", "arbeitnow"):
            targets.append((feed.title(), feed, ""))

    wf = WorkflowRun(
        user_id=user_id,
        workflow_type="scheduled_discovery",
        idempotency_key=key,
        status="running",
        current_stage="discovery_polling",
        input_json={"target_count": len(targets)},
    )
    db.add(wf)
    db.flush()

    total_found = 0
    total_created = 0
    failures = 0
    for label, prov, board in targets:
        try:
            res = await run_discovery_agent(db, user_id, prov, board)
            total_found += res["found"]
            total_created += res["created"]
            _log_step(
                db,
                wf.id,
                user_id,
                "discovery_agent",
                f"poll:{label}",
                "completed",
                f"Fetched {res['found']} listing(s) ({res['created']} new).",
            )
        except HTTPException as exc:
            failures += 1
            _log_step(
                db,
                wf.id,
                user_id,
                "discovery_agent",
                f"poll:{label}",
                "failed",
                f"Failed to poll {label}.",
                error_message=str(exc.detail),
            )

    wf.status = "completed" if failures == 0 or total_found > 0 else "failed"
    wf.current_stage = "completed"
    wf.result_json = {"found": total_found, "created": total_created, "failures": failures}
    wf.updated_at = utc_now()
    wf.completed_at = utc_now()
    record_audit(db, user_id, "discovery_agent", "scheduled_discovery_run", "workflow_run", wf.id, wf.result_json)
    db.commit()
    db.refresh(wf)
    return wf

