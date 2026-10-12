"""Job repository providing persistence operations for Job Description records."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.enums import JobStatus
from database.models import JobModel


class JobRepository:
    """Repository handling database operations for jobs."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_job(
        self,
        job_description: str,
        job_title: Optional[str] = None,
        status: JobStatus = JobStatus.CREATED,
    ) -> JobModel:
        """Create and persist a new job record."""
        status_val = status.value if isinstance(status, JobStatus) else str(status)
        job = JobModel(
            job_description=job_description.strip(),
            job_title=job_title.strip() if job_title else None,
            status=status_val,
        )
        self.session.add(job)
        self.session.flush()
        return job

    def get_job_by_id(self, job_id: int) -> Optional[JobModel]:
        """Retrieve a job by its primary key ID."""
        stmt = select(JobModel).where(JobModel.id == job_id)
        return self.session.scalar(stmt)

    def list_jobs(self, limit: int = 50, offset: int = 0) -> List[JobModel]:
        """List jobs ordered by creation time descending."""
        stmt = (
            select(JobModel)
            .order_by(JobModel.created_at.desc(), JobModel.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt).all())

    def update_job_status(
        self,
        job_id: int,
        status: JobStatus | str,
    ) -> Optional[JobModel]:
        """Update the status of an existing job."""
        job = self.get_job_by_id(job_id)
        if job is None:
            return None

        status_val = status.value if isinstance(status, JobStatus) else str(status)
        job.status = status_val
        self.session.flush()
        return job

    def delete_job(self, job_id: int) -> bool:
        """Delete a job and cascade delete all related resumes and analyses.

        Returns:
            True if deleted, False if not found.
        """
        job = self.get_job_by_id(job_id)
        if job is None:
            return False

        self.session.delete(job)
        self.session.flush()
        return True
