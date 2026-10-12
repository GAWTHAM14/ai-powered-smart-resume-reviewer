"""Job application service providing job management, JD validation, and reporting summaries."""

from typing import List, Optional
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.connection import session_scope
from database.enums import DBAnalysisStatus, JobStatus
from database.models import JobModel
from database.repositories.job_repository import JobRepository
from document_processing.validator import DocumentValidator
from services.models import JobSummary


class JobService:
    """Application service for creating and managing Job records.

    Enforces Job Description normalization and validation via DocumentValidator
    prior to database persistence (refinement 12).
    """

    def __init__(
        self,
        session_factory: sessionmaker[Session] | Engine,
        validator: Optional[DocumentValidator] = None,
    ) -> None:
        self.session_factory = session_factory
        self.validator = validator or DocumentValidator()

    @staticmethod
    def _to_summary(job: JobModel) -> JobSummary:
        """Convert a JobModel into a detached, safe JobSummary Pydantic instance."""
        total_resumes = len(job.resumes)
        completed_analyses = sum(
            1 for r in job.resumes if r.analysis_status == DBAnalysisStatus.COMPLETED.value
        )
        failed_resumes = sum(
            1 for r in job.resumes if r.analysis_status == DBAnalysisStatus.FAILED.value
        )

        return JobSummary(
            job_id=job.id,
            job_title=job.job_title,
            job_description=job.job_description,
            status=JobStatus(job.status),
            total_resumes=total_resumes,
            completed_analyses=completed_analyses,
            failed_resumes=failed_resumes,
            created_at=job.created_at.isoformat(),
            updated_at=job.updated_at.isoformat(),
        )

    def create_job(
        self,
        job_description: str,
        job_title: Optional[str] = None,
    ) -> JobSummary:
        """Validate, normalize, and persist a new job record.

        Args:
            job_description: Plain-text Job Description (minimum 50 chars).
            job_title: Optional title for the position.

        Returns:
            JobSummary containing the persisted job details.

        Raises:
            JobDescriptionValidationError: If description is too short or empty.
        """
        # 1. Normalize and validate JD via DocumentValidator (Refinement 12)
        validated_jd = self.validator.validate_job_description(
            text=job_description,
            job_title=job_title,
        )

        # 2. Persist to database
        with session_scope(self.session_factory) as session:
            job_repo = JobRepository(session)
            job = job_repo.create_job(
                job_description=validated_jd.text,
                job_title=validated_jd.job_title,
                status=JobStatus.CREATED,
            )
            session.flush()
            return self._to_summary(job)

    def get_job(self, job_id: int) -> Optional[JobSummary]:
        """Retrieve a job summary by its identifier."""
        with session_scope(self.session_factory) as session:
            job_repo = JobRepository(session)
            job = job_repo.get_job_by_id(job_id)
            if job is None:
                return None
            return self._to_summary(job)

    def list_jobs(self, limit: int = 50, offset: int = 0) -> List[JobSummary]:
        """List jobs ordered by newest first with pagination."""
        with session_scope(self.session_factory) as session:
            job_repo = JobRepository(session)
            jobs = job_repo.list_jobs(limit=limit, offset=offset)
            return [self._to_summary(j) for j in jobs]

    def delete_job(self, job_id: int) -> bool:
        """Delete a job and cascade delete its resumes and analyses."""
        with session_scope(self.session_factory) as session:
            job_repo = JobRepository(session)
            return job_repo.delete_job(job_id)
