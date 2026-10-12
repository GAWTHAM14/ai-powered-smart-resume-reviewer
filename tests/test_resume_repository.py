"""Unit tests for ResumeRepository."""

import pytest

from database.connection import create_database_engine, create_session_factory
from database.enums import (
    DBAnalysisStatus,
    DBExtractionStatus,
    ErrorStage,
)
from database.initialization import init_db
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository


@pytest.fixture
def repo_context():
    """Provide session, JobRepository, and ResumeRepository with in-memory SQLite."""
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    session_factory = create_session_factory(engine)
    session = session_factory()
    job_repo = JobRepository(session)
    resume_repo = ResumeRepository(session)
    try:
        yield session, job_repo, resume_repo
    finally:
        session.close()


def test_create_resume_initial_statuses(repo_context):
    """Verify newly created resume defaults to NOT_STARTED for both extraction and analysis."""
    session, job_repo, resume_repo = repo_context
    job = job_repo.create_job(job_description="Job for resume testing.")
    session.commit()

    resume = resume_repo.create_resume(
        job_id=job.id,
        original_file_name="alex_mercer.pdf",
        file_extension=".pdf",
        file_size=204800,
    )
    session.commit()

    assert resume.id is not None
    assert resume.extraction_status == DBExtractionStatus.NOT_STARTED.value
    assert resume.analysis_status == DBAnalysisStatus.NOT_STARTED.value
    assert resume.error_stage is None
    assert resume.error_message is None


def test_get_and_list_resumes_by_job(repo_context):
    """Verify querying resumes by job ID filters records accurately."""
    session, job_repo, resume_repo = repo_context
    job1 = job_repo.create_job(job_description="Job One.")
    job2 = job_repo.create_job(job_description="Job Two.")
    session.commit()

    r1 = resume_repo.create_resume(job1.id, "j1_res1.pdf", ".pdf", 1000)
    r2 = resume_repo.create_resume(job1.id, "j1_res2.pdf", ".pdf", 2000)
    r3 = resume_repo.create_resume(job2.id, "j2_res1.pdf", ".pdf", 3000)
    session.commit()

    resumes_j1 = resume_repo.list_resumes_by_job(job1.id)
    assert len(resumes_j1) == 2
    assert {r.id for r in resumes_j1} == {r1.id, r2.id}

    resumes_j2 = resume_repo.list_resumes_by_job(job2.id)
    assert len(resumes_j2) == 1
    assert resumes_j2[0].id == r3.id


def test_update_extraction_status(repo_context):
    """Verify updating extraction status and error details."""
    session, job_repo, resume_repo = repo_context
    job = job_repo.create_job(job_description="Job for extraction updates.")
    session.commit()

    resume = resume_repo.create_resume(job.id, "scanned.pdf", ".pdf", 50000)
    session.commit()

    # Update to OCR_REQUIRED with error stage and message
    updated = resume_repo.update_extraction_status(
        resume_id=resume.id,
        extraction_status=DBExtractionStatus.OCR_REQUIRED,
        error_stage=ErrorStage.EXTRACTION.value,
        error_message="Scanned or image-only PDF detected. OCR is not supported in this POC.",
    )
    session.commit()

    assert updated.extraction_status == DBExtractionStatus.OCR_REQUIRED.value
    assert updated.error_stage == ErrorStage.EXTRACTION.value
    assert "Scanned or image-only" in updated.error_message


def test_update_analysis_status(repo_context):
    """Verify updating analysis status through processing and completion."""
    session, job_repo, resume_repo = repo_context
    job = job_repo.create_job(job_description="Job for analysis status updates.")
    session.commit()

    resume = resume_repo.create_resume(job.id, "valid.pdf", ".pdf", 45000)
    session.commit()

    # Set to PROCESSING
    resume_repo.update_analysis_status(resume.id, DBAnalysisStatus.PROCESSING)
    session.commit()
    assert resume_repo.get_resume_by_id(resume.id).analysis_status == DBAnalysisStatus.PROCESSING.value

    # Set to COMPLETED
    resume_repo.update_analysis_status(resume.id, DBAnalysisStatus.COMPLETED)
    session.commit()
    assert resume_repo.get_resume_by_id(resume.id).analysis_status == DBAnalysisStatus.COMPLETED.value


def test_record_failure(repo_context):
    """Verify recording an explicit failure sets error fields and updates status."""
    session, job_repo, resume_repo = repo_context
    job = job_repo.create_job(job_description="Job for failure recording.")
    session.commit()

    resume = resume_repo.create_resume(job.id, "failing.pdf", ".pdf", 12000)
    session.commit()

    resume_repo.record_failure(
        resume_id=resume.id,
        error_stage=ErrorStage.AI_ANALYSIS,
        error_message="LLM API timeout after 30s.",
        analysis_status=DBAnalysisStatus.FAILED,
    )
    session.commit()

    loaded = resume_repo.get_resume_by_id(resume.id)
    assert loaded.analysis_status == DBAnalysisStatus.FAILED.value
    assert loaded.error_stage == ErrorStage.AI_ANALYSIS.value
    assert "LLM API timeout" in loaded.error_message
