import os
from app.core.logger import get_logger

GCP_PROJECT = os.getenv("GCP_PROJECT")
logger = get_logger(__name__)

logger.debug("Loaded worker config; gcp_project_set=%s", bool(GCP_PROJECT))
