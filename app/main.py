from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.routes import handleTask
from app.core.logger import get_logger
from app.services.database.database import init_db, close_db

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise the sync DB engine before the first request, close it on shutdown."""
    logger.info("🚀 Starting up: initialising DB connection")
    init_db()
    logger.info("✅ DB ready")
    yield
    logger.info("🛑 Shutting down: closing DB connection")
    close_db()

app = FastAPI(lifespan=lifespan)

@app.get("/")
def root():
    return {"status": "worker running"}


@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(handleTask.router, prefix="/api")
