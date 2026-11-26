import asyncio
from sqlalchemy import text
from app.services.database.database import get_session

async def increment_batch(batch_id: int):
    await asyncio.to_thread(_increment_batch_sync, batch_id)


def _increment_batch_sync(batch_id):
    Session = get_session()
    db = Session()
    try:
        db.execute(
            text("""
                UPDATE hiiai_core.batch
                SET processed_files = processed_files + 1
                WHERE batch_id = :batch_id
            """),
            {"batch_id": batch_id}
        )
        db.commit()
    finally:
        db.close()


async def try_complete_batch(batch_id: int) -> bool:
    return await asyncio.to_thread(_try_complete_batch_sync, batch_id)


def _try_complete_batch_sync(batch_id):
    Session = get_session()
    db = Session()
    try:
        result = db.execute(
            text("""
                UPDATE hiiai_core.batch
                SET status = 'COMPLETED'
                WHERE batch_id = :batch_id
                  AND processed_files >= total_files
                  AND status <> 'COMPLETED'
            """),
            {"batch_id": batch_id}
        )

        db.commit()
        return result.rowcount == 1
    finally:
        db.close()


def _get_batch_notification_email_sync(batch_id):
    Session = get_session()
    db = Session()
    try:
        result = db.execute(
            text("""
                SELECT notification_email
                FROM hiiai_core.batch
                WHERE batch_id = :batch_id
            """),
            {"batch_id": batch_id}
        ).fetchone()

        return result[0] if result else None
    finally:
        db.close()


async def get_batch_notification_email(batch_id: int):
    return await asyncio.to_thread(_get_batch_notification_email_sync, batch_id)


def _mark_email_sent_sync(batch_id: int):
    Session = get_session()
    db = Session()

    try:
        result = db.execute(
            text("""
                UPDATE hiiai_core.batch
                SET email_sent = TRUE,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = :batch_id
                  AND email_sent = FALSE
            """),
            {"batch_id": batch_id}
        )

        db.commit()

        return result.rowcount == 1

    finally:
        db.close()


async def mark_email_sent(batch_id: int):
    return await asyncio.to_thread(
        _mark_email_sent_sync,
        batch_id
    )