# app/repositories/application_repo.py

from sqlalchemy import update
from app.models.application import Application
from app.core.logger import get_logger


def _derive_application_status(score, authenticity):
    try:
        score_value = float(score) if score is not None else None
        authenticity_value = float(authenticity) if authenticity is not None else None
    except (TypeError, ValueError):
        return None

    if score_value is None or authenticity_value is None:
        return None

    if score_value >= 50 and authenticity_value >= 50:
        return "Move to Next Round"

    if score_value >= 50 and authenticity_value < 50:
        return "On Hold"

    if score_value < 50 and authenticity_value >= 50:
        return "On Hold"

    return "Rejected"


logger = get_logger(__name__)


def update_application_result(session, application_id: str, result: dict):
    if result.get("status") == "failed":
        stmt = (
            update(Application)
            .where(Application.application_id == application_id)
            .values(
                processing_status="FAILED",
                feedback=result.get("error")
            )
        )

        session.execute(stmt)
        return
    """Sync SQLAlchemy update — session is a standard (sync) Session."""
    logger.info(
        "Preparing application update for application_id=%s status=%s",
        application_id,
        result.get("status", "completed"),
    )
    logger.info(
        "Saving application result application_id=%s",
        application_id,
    )

    data = result.get("results", [{}])[0]
    derived_status = _derive_application_status(
        data.get("score"),
        data.get("authenticityQuotient"),
    )

    stmt = (
        update(Application)
        .where(Application.application_id == application_id)
        .values(
            status=derived_status,
            processing_status="COMPLETED",
            fitness_score=data.get("score"),
            fakeness_score=data.get("authenticityQuotient"),
            feedback=data.get("feedback"),
            detailed_assessment=data.get("detailed_assessment"),
        )
    )

    res = session.execute(stmt)
    logger.info("Rows affected: %s", res.rowcount)
    logger.info(
        "Executed application update for application_id=%s derived_status=%s",
        application_id,
        derived_status,
    )
