from dataclasses import dataclass
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.common import RetryPolicy


@dataclass
class PipelineInput:
    user_id: str
    job_id: str
    workflow_run_id: str


@activity.defn
async def qualification_and_matching_activity(data: PipelineInput) -> dict:
    from .database import SessionLocal
    from .orchestration import run_qualification_and_matching_agent

    db = SessionLocal()
    try:
        return await run_qualification_and_matching_agent(db, data.user_id, data.job_id)
    finally:
        db.close()


@activity.defn
async def resume_generation_activity(data: PipelineInput) -> str:
    from .database import SessionLocal
    from .orchestration import run_resume_agent

    db = SessionLocal()
    try:
        art = run_resume_agent(db, data.user_id, data.job_id)
        return art.id
    finally:
        db.close()


@activity.defn
async def prepare_application_activity(data: PipelineInput, artifact_id: str) -> str:
    from .database import SessionLocal
    from .orchestration import run_application_agent

    db = SessionLocal()
    try:
        _app, approval = run_application_agent(
            db,
            data.user_id,
            data.job_id,
            workflow_id=data.workflow_run_id,
            artifact_id=artifact_id,
        )
        return approval.id
    finally:
        db.close()


@workflow.defn
class JobPipelineWorkflow:
    def __init__(self) -> None:
        self.stage = "queued"
        self.approval_decision: str | None = None

    @workflow.signal
    def submit_approval(self, decision: str) -> None:
        self.approval_decision = decision

    @workflow.query
    def get_stage(self) -> str:
        return self.stage

    @workflow.run
    async def run(self, data: PipelineInput) -> dict:
        retry = RetryPolicy(
            maximum_attempts=3,
            initial_interval=timedelta(seconds=2),
            maximum_interval=timedelta(seconds=30),
        )
        self.stage = "qualification_and_matching"
        match_res = await workflow.execute_activity(
            qualification_and_matching_activity,
            data,
            start_to_close_timeout=timedelta(seconds=60),
            retry_policy=retry,
        )

        self.stage = "resume_generation"
        artifact_id = await workflow.execute_activity(
            resume_generation_activity,
            data,
            start_to_close_timeout=timedelta(seconds=60),
            retry_policy=retry,
        )

        self.stage = "approval_wait"
        approval_id = await workflow.execute_activity(
            prepare_application_activity,
            args=[data, artifact_id],
            start_to_close_timeout=timedelta(seconds=60),
            retry_policy=retry,
        )

        await workflow.wait_condition(
            lambda: self.approval_decision is not None,
            timeout=timedelta(days=7),
        )
        self.stage = "completed" if self.approval_decision == "approved" else "rejected"
        return {
            "score": match_res.get("score"),
            "artifact_id": artifact_id,
            "approval_id": approval_id,
            "decision": self.approval_decision,
        }
