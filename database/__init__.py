"""SQLite and SQLAlchemy persistence package for AI-Powered Smart Resume Reviewer."""

from database.base import Base
from database.connection import (
    create_database_engine,
    create_session_factory,
    get_default_engine,
    get_default_session_factory,
    session_scope,
)
from database.enums import (
    DBAnalysisStatus,
    DBExtractionStatus,
    ErrorStage,
    JobStatus,
)
from database.initialization import drop_db, init_db
from database.models import CandidateAnalysisModel, JobModel, ResumeModel
from database.repositories import (
    AnalysisRepository,
    JobRepository,
    ResumeRepository,
    parse_numeric_id,
)

__all__ = [
    "AnalysisRepository",
    "Base",
    "CandidateAnalysisModel",
    "DBAnalysisStatus",
    "DBExtractionStatus",
    "ErrorStage",
    "JobModel",
    "JobRepository",
    "JobStatus",
    "ResumeModel",
    "ResumeRepository",
    "create_database_engine",
    "create_session_factory",
    "drop_db",
    "get_default_engine",
    "get_default_session_factory",
    "init_db",
    "parse_numeric_id",
    "session_scope",
]
