from sqlalchemy import Column, String, JSON, DateTime, BigInteger, String, Numeric, Enum
from sqlalchemy.orm import declarative_base
from sqlalchemy.dialects.postgresql import JSONB
import datetime
from app.core.logger import get_logger

Base = declarative_base()
logger = get_logger(__name__)


class Application(Base):
    __tablename__ = "application"
    __table_args__ = {"schema": "hiiai_core"}

    application_id = Column(String(30), primary_key=True)
    status = Column(String(50))
    processing_status = Column(String(50))
    fitness_score = Column(Numeric(5, 2))
    fakeness_score = Column(Numeric(5, 2))
    feedback = Column(String)
    detailed_assessment = Column(JSONB, nullable=True)


logger.debug("Application ORM model registered")
