import asyncio

from fastapi import APIRouter, Request
from langfuse import get_client
from pydantic import BaseModel, Field, StrictInt, StrictStr

from app.core.logger import get_logger
from app.usecases.process_application import process_application

logger = get_logger(__name__)
router = APIRouter()
langfuse = get_client()


class WorkerTaskPayload(BaseModel):
    application_id: StrictStr = Field(min_length=1, max_length=100)
    batch_id: StrictInt = Field(gt=0)
    bucket: StrictStr = Field(min_length=1)
    file_path: StrictStr = Field(min_length=1)
    job_description: StrictStr


@router.post("/task")
async def task_handler(payload: WorkerTaskPayload, request: Request):
    data = payload.model_dump()

    logger.info(
        "Received worker event for application_id=%s batch_id=%s",
        payload.application_id,
        payload.batch_id,
    )

    try:
        with langfuse.start_as_current_observation(
            as_type="span",
            name="process-application",
            metadata={
                "application_id": payload.application_id,
                "batch_id": payload.batch_id,
                "cloud_task_retry_count": request.headers.get(
                    "X-CloudTasks-TaskRetryCount", "0"
                ),
            },
        ) as span:
            await process_application(data)
            span.update(output={"request_result": "returned_successfully"})
    finally:
        try:
            # flush() blocks, so run it off the FastAPI event loop.
            await asyncio.to_thread(langfuse.flush)
        except Exception:
            logger.exception("Failed to export Langfuse trace")

    logger.info(
        "Completed worker event for application_id=%s",
        payload.application_id,
    )
    return {"status": "ok"}