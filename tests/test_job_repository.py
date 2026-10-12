"""Unit tests for JobRepository."""

import pytest

from database.connection import create_database_engine, create_session_factory
from database.enums import JobStatus
from database.initialization import init_db
from database.repositories.job_repository import JobRepository


@pytest.fixture
def job_repo():
    """Provide JobRepository with an isolated in-memory SQLite session."""
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    session_factory = create_session_factory(engine)
    session = session_factory()
    repo = JobRepository(session)
    try:
        yield repo
    finally:
        session.close()


def test_create_and_get_job(job_repo):
    """Verify job creation and retrieval by primary key ID."""
    job = job_repo.create_job(
        job_description="Senior Python Engineer needed for high scale platform.",
        job_title="Lead Python Developer",
    )
    job_repo.session.commit()

    assert job.id is not None
    assert job.job_title == "Lead Python Developer"
    assert job.status == JobStatus.CREATED.value

    retrieved = job_repo.get_job_by_id(job.id)
    assert retrieved is not None
    assert retrieved.id == job.id
    assert "Senior Python Engineer" in retrieved.job_description


def test_get_nonexistent_job_returns_none(job_repo):
    """Verify querying non-existent job ID returns None."""
    assert job_repo.get_job_by_id(99999) is None


def test_list_jobs_pagination(job_repo):
    """Verify job listing with limits and descending creation ordering."""
    for i in range(5):
        job_repo.create_job(
            job_description=f"Job description number {i} for listing test.",
            job_title=f"Position {i}",
        )
    job_repo.session.commit()

    jobs = job_repo.list_jobs(limit=3, offset=0)
    assert len(jobs) == 3
    assert jobs[0].job_title == "Position 4"  # Newest first

    remaining_jobs = job_repo.list_jobs(limit=10, offset=3)
    assert len(remaining_jobs) == 2


def test_update_job_status(job_repo):
    """Verify transitioning job status through lifecycle states."""
    job = job_repo.create_job(job_description="Job for status transition tests.")
    job_repo.session.commit()

    # Update to PROCESSING
    updated = job_repo.update_job_status(job.id, JobStatus.PROCESSING)
    job_repo.session.commit()
    assert updated.status == JobStatus.PROCESSING.value

    # Update to PARTIALLY_COMPLETED
    updated2 = job_repo.update_job_status(job.id, JobStatus.PARTIALLY_COMPLETED)
    job_repo.session.commit()
    assert updated2.status == JobStatus.PARTIALLY_COMPLETED.value

    # Update non-existent job returns None
    assert job_repo.update_job_status(99999, JobStatus.COMPLETED) is None


def test_delete_job(job_repo):
    """Verify job deletion returns True on success and False on non-existent ID."""
    job = job_repo.create_job(job_description="Job to be deleted.")
    job_repo.session.commit()

    assert job_repo.delete_job(job.id) is True
    job_repo.session.commit()
    assert job_repo.get_job_by_id(job.id) is None
    assert job_repo.delete_job(job.id) is False
