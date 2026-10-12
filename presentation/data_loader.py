"""Presentation read boundary for loading detached job data from SQLite.

Strictly preserves architectural refinement 8:
Opens a controlled read session, converts ORM records into detached presentation-safe
dictionaries and Pydantic read models, closes the session, and passes detached values
to individual UI renderer components.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.connection import session_scope
from database.enums import DBAnalysisStatus, DBExtractionStatus
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.resume_repository import ResumeRepository
from services.job_service import JobService
from services.models import JobSummary


@dataclass
class PresentationJobData:
    """Detached data container for rendering an entire job evaluation."""

    job: JobSummary
    analyses: List[Dict[str, Any]]
    failed_resumes: List[Dict[str, Any]]


def load_presentation_data(
    job_id: int,
    session_factory: sessionmaker[Session] | Engine,
    job_service: JobService,
) -> Optional[PresentationJobData]:
    """Retrieve all detached presentation data for a specific Job ID.

    Guarantees no active ORM entities or open sessions are passed to renderer components.
    """
    job_summary = job_service.get_job(job_id)
    if job_summary is None:
        return None

    analyses_data: List[Dict[str, Any]] = []
    failed_resumes_data: List[Dict[str, Any]] = []

    with session_scope(session_factory) as session:
        analysis_repo = AnalysisRepository(session)
        resume_repo = ResumeRepository(session)

        # 1. Load completed analyses and convert to detached presentation dictionaries
        orm_analyses = analysis_repo.list_analyses_by_job_id(job_id)
        for analysis in orm_analyses:
            analyses_data.append(analysis_repo.to_presentation_dict(analysis))

        # 2. Load all resumes and extract failed / incomplete items
        all_resumes = resume_repo.list_resumes_by_job(job_id)
        for r in all_resumes:
            is_failed_analysis = r.analysis_status == DBAnalysisStatus.FAILED.value
            is_failed_extraction = r.extraction_status in (
                DBExtractionStatus.EXTRACTION_FAILED.value,
                DBExtractionStatus.VALIDATION_FAILED.value,
                DBExtractionStatus.OCR_REQUIRED.value,
            )

            if is_failed_analysis or is_failed_extraction:
                failed_resumes_data.append(
                    {
                        "resume_id": r.id,
                        "file_name": r.original_file_name,
                        "error_stage": r.error_stage or "UNKNOWN",
                        "error_message": r.error_message or "An error occurred during processing.",
                        "extraction_status": r.extraction_status,
                        "analysis_status": r.analysis_status,
                    }
                )

    return PresentationJobData(
        job=job_summary,
        analyses=analyses_data,
        failed_resumes=failed_resumes_data,
    )
