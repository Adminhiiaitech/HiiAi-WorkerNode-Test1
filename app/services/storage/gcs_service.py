# from google.cloud import storage
# from app.core.logger import get_logger

# _client = None

# def get_gcs_client():
#     global _client
#     if _client is None:
#         _client = storage.Client()
#     return _client

# logger = get_logger(__name__)


# def download_file(path: str) -> bytes:
#     logger.info("Downloading file from GCS path=%s", path)
#     client = get_gcs_client()

#     bucket_name, blob_name = path.replace("gs://", "").split("/", 1)

#     bucket = client.bucket(bucket_name)
#     blob = bucket.blob(blob_name)

#     content = blob.download_as_bytes()
#     logger.info(
#         "Downloaded file from GCS bucket=%s blob=%s bytes=%s",
#         bucket_name,
#         blob_name,
#         len(content),
#     )
#     return content
