# app/services/db_service.py
#
# DB operations are SYNC (pymysql) but called via asyncio.to_thread()
# so they don't block the FastAPI event loop.

import asyncio
from sqlalchemy import text
from app.repositories.application_repo import update_application_result
from app.services.database.database import get_session


def _sync_update_application(application_id: str, result: dict):
    """Synchronous DB write — runs in a threadpool via asyncio.to_thread."""
    Session = get_session()
    db = Session()
    try:
        update_application_result(db, application_id, result)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


async def update_application(application_id: str, result: dict):
    """Async wrapper — offloads the sync DB write to a threadpool thread."""
    await asyncio.to_thread(_sync_update_application, application_id, result)


def _sync_is_processed(application_id: str) -> bool:
    Session = get_session()
    db = Session()
    try:
        result = db.execute(
            text("""
                SELECT processing_status
                FROM hiiai_core.application
                WHERE application_id = :id
            """),
            {"id": application_id},
        ).fetchone()

        return result is not None and result[0] == "COMPLETED"
    finally:
        db.close()


async def is_already_processed(application_id: str) -> bool:
    return await asyncio.to_thread(_sync_is_processed, application_id)


def _sync_complete_application_and_batch(
    application_id: str,
    batch_id: int | None,
    result: dict,
) -> bool:
    items = result.get("results")

    if (
        result.get("status") != "completed"
        or not isinstance(items, list)
        or len(items) != 1
    ):
        raise ValueError("Expected exactly one completed application result")

    scored = items[0]
    if (
        not isinstance(scored, dict)
        or "score" not in scored
        or "authenticityQuotient" not in scored
    ):
        raise ValueError("Completed result is missing scores")

    Session = get_session()

    with Session.begin() as db:
        application = (
            db.execute(
                text("""
                SELECT batch_id, processing_status
                FROM hiiai_core.application
                WHERE application_id = :application_id
                FOR UPDATE
            """),
                {"application_id": application_id},
            )
            .mappings()
            .one_or_none()
        )

        if application is None:
            raise ValueError(f"Application {application_id} does not exist")

        if application["batch_id"] != batch_id:
            raise ValueError(
                f"Application {application_id} does not belong to batch {batch_id}"
            )

        if application["processing_status"] == "COMPLETED":
            return False  # Already saved and counted.

        was_failed = application["processing_status"] == "FAILED"

        # Saves score, feedback, recruitment decision, and COMPLETED status.
        update_application_result(db, application_id, result)

        if batch_id is None:
            return False

        batch = (
            db.execute(
                text("""
                UPDATE hiiai_core.batch
                SET processed_files = processed_files + 1,
                    failed_files = failed_files - :was_failed,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = :batch_id
                  AND failed_files >= :was_failed
                  AND (
                      processed_files + failed_files < total_files
                      OR :was_failed = 1
                  )
                RETURNING
                    processed_files,
                    failed_files,
                    total_files,
                    status AS previous_status
            """),
                {
                    "batch_id": batch_id,
                    "was_failed": 1 if was_failed else 0,
                },
            )
            .mappings()
            .one_or_none()
        )

        if batch is None:
            raise ValueError(
                f"Batch {batch_id} is missing or its counts are inconsistent"
            )

        processed = batch["processed_files"]
        failed = batch["failed_files"]
        total = batch["total_files"]

        if processed + failed > total:
            raise ValueError("Batch counts exceed total_files")

        if processed + failed < total:
            new_status = "PROCESSING"
        elif failed == 0:
            new_status = "COMPLETED"
        elif processed == 0:
            new_status = "FAILED"
        else:
            new_status = "PARTIAL_FAILED"

        db.execute(
            text("""
                UPDATE hiiai_core.batch
                SET status = :status,
                    completed_at = CASE
                        WHEN :finished THEN CURRENT_TIMESTAMP
                        ELSE NULL
                    END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = :batch_id
            """),
            {
                "batch_id": batch_id,
                "status": new_status,
                "finished": processed + failed == total,
            },
        )

        # Keep your existing email behavior: send only when all succeeded.
        return new_status == "COMPLETED" and batch["previous_status"] != "COMPLETED"


async def complete_application_and_batch(
    application_id: str,
    batch_id: int | None,
    result: dict,
) -> bool:
    return await asyncio.to_thread(
        _sync_complete_application_and_batch,
        application_id,
        batch_id,
        result,
    )


def _sync_fail_application_and_batch(
    application_id: str,
    batch_id: int | None,
    error_message: str,
) -> None:
    Session = get_session()

    with Session.begin() as db:
        application = (
            db.execute(
                text("""
                SELECT batch_id, processing_status
                FROM hiiai_core.application
                WHERE application_id = :application_id
                FOR UPDATE
            """),
                {"application_id": application_id},
            )
            .mappings()
            .one_or_none()
        )

        if application is None:
            raise ValueError(f"Application {application_id} does not exist")

        if application["batch_id"] != batch_id:
            raise ValueError(
                f"Application {application_id} does not belong to batch {batch_id}"
            )

        if application["processing_status"] == "COMPLETED":
            return  # Never overwrite a successful application.

        if application["processing_status"] == "FAILED":
            return  # This failure was already counted.

        update_application_result(
            db,
            application_id,
            {"status": "failed", "error": error_message[:2000]},
        )

        if batch_id is None:
            return

        batch = (
            db.execute(
                text("""
                UPDATE hiiai_core.batch
                SET failed_files = failed_files + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = :batch_id
                  AND processed_files + failed_files < total_files
                RETURNING processed_files, failed_files, total_files
            """),
                {"batch_id": batch_id},
            )
            .mappings()
            .one_or_none()
        )

        if batch is None:
            raise ValueError(
                f"Batch {batch_id} is missing or its counts are already full"
            )

        processed = batch["processed_files"]
        failed = batch["failed_files"]
        total = batch["total_files"]

        if processed + failed < total:
            new_status = "PROCESSING"
        elif processed == 0:
            new_status = "FAILED"
        else:
            new_status = "PARTIAL_FAILED"

        db.execute(
            text("""
                UPDATE hiiai_core.batch
                SET status = :status,
                    completed_at = CASE
                        WHEN :finished THEN CURRENT_TIMESTAMP
                        ELSE NULL
                    END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = :batch_id
            """),
            {
                "batch_id": batch_id,
                "status": new_status,
                "finished": processed + failed == total,
            },
        )


async def fail_application_and_batch(
    application_id: str,
    batch_id: int | None,
    error_message: str,
) -> None:
    await asyncio.to_thread(
        _sync_fail_application_and_batch,
        application_id,
        batch_id,
        error_message,
    )


async def get_application_job_details(application_id: str):
    return await asyncio.to_thread(_get_application_job_details_sync, application_id)


def _get_application_job_details_sync(application_id: str):
    Session = get_session()

    with Session() as db:
        result = (
            db.execute(
                text("""
                SELECT
                    j.job_id,
                    j.job_description,
                    j.min_experience,
                    j.max_experience,
                    COALESCE(
                        ARRAY_AGG(DISTINCT js.skill_name)
                            FILTER (WHERE js.type = 'required'),
                        ARRAY[]::varchar[]
                    ) AS required_skills,
                    COALESCE(
                        ARRAY_AGG(DISTINCT js.skill_name)
                            FILTER (WHERE js.type = 'good_to_have'),
                        ARRAY[]::varchar[]
                    ) AS optional_skills
                FROM hiiai_core.application a
                JOIN hiiai_core.job j
                    ON a.job_id = j.job_id
                JOIN hiiai_core.batch b
                    ON a.batch_id = b.batch_id
                LEFT JOIN hiiai_core.jobskill js
                    ON js.job_id = j.job_id
                WHERE a.application_id = :application_id
                  AND b.job_id = j.job_id
                  AND b.tenant_id = j.tenant_id
                GROUP BY
                    j.job_id,
                    j.job_description,
                    j.min_experience,
                    j.max_experience
            """),
                {"application_id": application_id},
            )
            .mappings()
            .one_or_none()
        )

        if not result:
            raise ValueError("Application or related job not found")

        return dict(result)
