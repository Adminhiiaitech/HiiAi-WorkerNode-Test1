import os
from supabase import create_client, Client
from app.core.logger import get_logger

logger = get_logger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

_client: Client | None = None

def get_supabase_client() -> Client:
    global _client

    if _client is None:
        if not SUPABASE_URL:
            raise RuntimeError("SUPABASE_URL is not configured")

        if not SUPABASE_SECRET_KEY:
            raise RuntimeError("SUPABASE_SECRET_KEY is not configured")

        _client = create_client(
            SUPABASE_URL,
            SUPABASE_SECRET_KEY,
        )

    return _client


def download_file(bucket_name: str, file_path: str,) -> bytes:

    logger.info(
        "Downloading file from Supabase Storage " "bucket=%s path=%s",
        bucket_name,
        file_path,
    )

    client = get_supabase_client()

    content = client.storage.from_(bucket_name).download(file_path)

    logger.info(
        "Downloaded file from Supabase Storage " "bucket=%s path=%s bytes=%s",
        bucket_name,
        file_path,
        len(content),
    )

    return content
