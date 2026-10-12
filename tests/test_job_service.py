"""Unit tests for JobService."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.enums import JobStatus
from database.initialization import init_db
from document_processing.exceptions import JobDescriptionValidationError
from services.job_service import JobService
from services.models import JobSummary


@pytest.fixture
def db_engine():
    """Create an isolated in-memory SQLite database."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
def job_service(db_engine):
    """Instantiate JobService bound to the test database."""
    return JobService(session_factory=db_engine)


def test_create_job_valid(job_service):
    """Verify creating a job normalizes JD and persists with CREATED status."""
    raw_jd = """
    We are seeking a Senior Python Engineer with 5+ years of experience.
    Proficiency in FastAPI, PostgreSQL, Docker, and Kubernetes is required.
    Strong problem-solving skills and distributed systems design background.
    """
    summary = job_service.create_job(
        job_description=raw_jd,
        job_title="Senior Python Engineer",
    )

    assert isinstance(summary, JobSummary)
    assert summary.job_id > 0
    assert summary.job_title == "Senior Python Engineer"
    assert "FastAPI, PostgreSQL" in summary.job_description
    assert summary.status == JobStatus.CREATED
    assert summary.total_resumes == 0
    assert summary.completed_analyses == 0
    assert summary.failed_resumes == 0


def test_create_job_too_short_jd_raises_validation_error(job_service):
    """Verify JobDescriptionValidationError is raised when JD is under 50 characters."""
    with pytest.raises(JobDescriptionValidationError):
        job_service.create_job(
            job_description="Too short JD",
            job_title="Developer",
        )


def test_get_job_exists_and_nonexistent(job_service):
    """Verify retrieving existing job and None for non-existent ID."""
    jd = "A valid long job description that clearly exceeds fifty characters for testing purposes."
    created = job_service.create_job(job_description=jd, job_title="DevOps Lead")

    retrieved = job_service.get_job(created.job_id)
    assert retrieved is not None
    assert retrieved.job_id == created.job_id
    assert retrieved.job_title == "DevOps Lead"

    assert job_service.get_job(99999) is None


def test_list_jobs_with_pagination(job_service):
    """Verify list_jobs returns summaries ordered newest first."""
    for i in range(5):
        jd = f"Valid job description number {i} with sufficient text length to exceed fifty characters."
        job_service.create_job(job_description=jd, job_title=f"Role {i}")

    jobs = job_service.list_jobs(limit=3, offset=0)
    assert len(jobs) == 3
    assert jobs[0].job_title == "Role 4"

    remaining = job_service.list_jobs(limit=10, offset=3)
    assert len(remaining) == 2


def test_delete_job(job_service):
    """Verify deleting a job returns True and removes it from database."""
    jd = "A valid long job description that clearly exceeds fifty characters for testing purposes."
    created = job_service.create_job(job_description=jd, job_title="To Delete")

    assert job_service.delete_job(created.job_id) is True
    assert job_service.get_job(created.job_id) is None
    assert job_service.delete_job(created.job_id) is False
