import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from .config import settings
from .temporal_workflows import (
    JobPipelineWorkflow,
    prepare_application_activity,
    qualification_and_matching_activity,
    resume_generation_activity,
)

logger = logging.getLogger("apply_maxx.temporal_worker")


async def run_worker() -> None:
    cfg = settings()
    if not cfg.temporal_address:
        raise RuntimeError("TEMPORAL_ADDRESS must be set to start the Temporal worker")

    client = await Client.connect(cfg.temporal_address, namespace=cfg.temporal_namespace)
    worker = Worker(
        client,
        task_queue=cfg.temporal_task_queue,
        workflows=[JobPipelineWorkflow],
        activities=[
            qualification_and_matching_activity,
            resume_generation_activity,
            prepare_application_activity,
        ],
    )
    logger.info("Starting Temporal worker on queue %s", cfg.temporal_task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(run_worker())
