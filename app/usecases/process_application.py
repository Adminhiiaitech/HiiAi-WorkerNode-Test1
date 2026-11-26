from app.processors.pipeline import process_pipeline
from app.services.storage.supabase_storage_service import download_file
from app.services.database.db_service import (
    fail_application_and_batch,
    is_already_processed,
    complete_application_and_batch,
)
from app.core.logger import get_logger
import os
import mimetypes
import asyncio

from app.services.communication.email_service import send_email
from app.services.database.db_service import get_application_job_details
from app.services.ai.evaluation_selector import get_fitness_evaluation_engine

logger = get_logger(__name__)


async def process_application(data: dict):
    application_id = data["application_id"]
    batch_id = data.get("batch_id")
    # ✅ Idempotency
    if await is_already_processed(application_id):
        logger.info(f"Skipping duplicate {application_id}")

        return

    logger.info("Processing incoming task for application_id=%s", application_id)

    bucket_name = data.get("bucket")
    file_path = data.get("file_path")

    if not bucket_name:
        raise ValueError("No 'bucket' provided in worker message")

    if not file_path:
        raise ValueError("No 'file_path' provided in worker message")

    file_name = file_path.split("/")[-1]
    file_type = get_file_type(file_path)

    files = [
        {
            "name": file_name,
            "path": file_path,
            "bucket": bucket_name,
            "type": file_type,
        }
    ]

    logger.info(
        "Prepared %s source file(s) for application_id=%s",
        len(files),
        application_id,
    )

    logger.info(
        "Processing application_id=%s with %s files",
        application_id,
        len(files),
    )

    files_data = []

    try:
        engine = get_fitness_evaluation_engine()
        job_description = data.get("job_description", "")
        jev_job_description = ""
        required_skills = []
        optional_skills = []
        min_experience = None
        max_experience = None

        if engine == "jev":
            job_details = await get_application_job_details(application_id)
            jev_job_description = job_details["job_description"] or ""
            required_skills = job_details["required_skills"] or []
            optional_skills = job_details["optional_skills"] or []
            min_experience = job_details.get("min_experience")
            max_experience = job_details.get("max_experience")

            if not isinstance(required_skills, list) or any(
                not isinstance(skill, str) for skill in required_skills
            ):
                raise ValueError("JEV required skills must be a list of strings")
            if not isinstance(optional_skills, list) or any(
                not isinstance(skill, str) for skill in optional_skills
            ):
                raise ValueError("JEV optional skills must be a list of strings")

            required_skills = [
                skill.strip() for skill in required_skills if skill.strip()
            ]
            optional_skills = [
                skill.strip() for skill in optional_skills if skill.strip()
            ]

            if not jev_job_description.strip():
                raise ValueError("JEV job description is missing")
            if not required_skills:
                raise ValueError("JEV required skills are missing")

            job_description = jev_job_description

        # ----------------------------
        # Download files
        # ----------------------------
        # parallel downloads
        tasks = [
            asyncio.to_thread(download_file, f["bucket"], f["path"]) for f in files
        ]

        contents = await asyncio.gather(*tasks)

        for f, content in zip(files, contents):
            files_data.append(
                {"name": f["name"], "type": f["type"], "content": content}
            )
            logger.info(
                "Downloaded source file for application_id=%s file=%s",
                application_id,
                f["name"],
            )

        # ----------------------------
        # Process pipeline
        # ----------------------------
        logger.info("Running pipeline for application_id=%s", application_id)
        result = await process_pipeline(
            files_data,
            job_description,
            jev_job_description=jev_job_description,
            required_skills=required_skills,
            optional_skills=optional_skills,
            min_experience=min_experience,
            max_experience=max_experience,
            engine=engine,
        )
        logger.info(
            "Pipeline completed for application_id=%s with %s result entries",
            application_id,
            len(result["results"]),
        )

        # ----------------------------
        # Update DB SUCCESS
        # ----------------------------
        logger.info(
            "Persisting successful result for application_id=%s", application_id
        )
        should_send = await complete_application_and_batch(
            application_id,
            batch_id,
            result,
        )

        if should_send:
            logger.info("🎯 Batch %s completed", batch_id)

            try:
                await send_email(batch_id)
            except Exception:
                logger.exception(
                    "Email sending failed for batch_id=%s",
                    batch_id,
                )

        logger.info("Completed application_id=%s", application_id)

    except Exception as e:
        logger.exception("Failed application_id=%s", application_id)

        # ----------------------------
        # Update DB FAILURE (best-effort — don't let this mask the real error)
        # ----------------------------
        logger.info("Persisting failure result for application_id=%s", application_id)
        try:
            await fail_application_and_batch(
                application_id,
                batch_id,
                str(e),
            )
        except Exception as db_err:
            logger.error(
                "ALSO failed to persist failure for application_id=%s: %s",
                application_id,
                db_err,
            )

        raise


def get_file_type(path: str) -> str:
    mime_type, _ = mimetypes.guess_type(path)
    if mime_type:
        return mime_type.split("/")[-1]

    _, ext = os.path.splitext(path)
    if ext:
        return ext.replace(".", "").lower()

    return "unknown"
