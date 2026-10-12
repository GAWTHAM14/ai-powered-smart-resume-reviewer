"""Unit tests for ReportingDataService."""

import pytest
from sqlalchemy import create_engine

from ai.enums import AnalysisStatus, FitCategory
from ai.models import ResumeAnalysisResult
from database.enums import DBAnalysisStatus, DBExtractionStatus, ErrorStage, JobStatus
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from reporting.data_service import ReportingDataService
from reporting.exceptions import (
    NoSuccessfulAnalysesError,
    ReportJobNotFoundError,
    ReportNotEligibleError,
)
from services.job_service import JobService


@pytest.fixture
def db_engine():
    """Isolated in-memory SQLite database engine."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
def data_service(db_engine):
    """Instantiate ReportingDataService."""
    return ReportingDataService(session_factory=db_engine)


def populate_test_job(
    db_engine,
    job_status: JobStatus,
    num_successes: int = 1,
    num_failures: int = 0,
) -> int:
    """Helper to populate a test job with resumes and analyses."""
    from database.connection import session_scope

    with session_scope(db_engine) as session:
        j_repo = JobRepository(session)
        r_repo = ResumeRepository(session)
        an_repo = AnalysisRepository(session)

        job = j_repo.create_job(
            job_description="Seeking a Senior Python Engineer with 5+ years experience in FastAPI and PostgreSQL.",
            job_title="Senior Python Engineer",
            status=job_status,
        )
        session.flush()

        # Add successes
        for i in range(num_successes):
            resume = r_repo.create_resume(
                job_id=job.id,
                original_file_name=f"candidate_{i}.pdf",
                file_extension="pdf",
                file_size=1024,
                extraction_status=DBExtractionStatus.EXTRACTED,
                analysis_status=DBAnalysisStatus.COMPLETED,
            )
            session.flush()

            analysis_result = ResumeAnalysisResult(
                analysis_id=f"an-test-{i}",
                job_id=job.id,
                resume_id=resume.id,
                file_name=resume.original_file_name,
                status=AnalysisStatus.COMPLETED,
                calculated_skill_match_percentage=80 + i * 5,
                llm_skill_match_percentage=80 + i * 5,
                fit_category=FitCategory.GOOD_MATCH,
                justification="Demonstrates required experience.",
                required_skills=["Python", "FastAPI", "PostgreSQL"],
                matching_skills=["Python", "FastAPI"],
                missing_skills=["PostgreSQL"],
                strengths=["Python proficiency"],
                improvement_areas=["PostgreSQL query tuning"],
                technical_questions=[f"Tech Q{q}" for q in range(1, 6)],
                behavioural_questions=["Behav Q1", "Behav Q2"],
                warnings=[],
                provider_name="mock",
                model_name="mock-model",
                prompt_version="1.0.0",
            )
            an_repo.save_analysis(analysis_result)

        # Add failures
        for i in range(num_failures):
            fail_resume = r_repo.create_resume(
                job_id=job.id,
                original_file_name=f"failed_{i}.pdf",
                file_extension="pdf",
                file_size=500,
            )
            session.flush()
            r_repo.record_failure(
                resume_id=fail_resume.id,
                error_stage=ErrorStage.EXTRACTION,
                error_message="Corrupted PDF bytes.",
                extraction_status=DBExtractionStatus.EXTRACTION_FAILED,
            )

        return job.id


def test_completed_job_data_extraction(data_service, db_engine):
    """Verify loading a COMPLETED job extracts valid detached ReportInput."""
    job_id = populate_test_job(db_engine, JobStatus.COMPLETED, num_successes=2, num_failures=0)

    report_input = data_service.get_report_data(job_id)

    assert report_input.job_id == job_id
    assert report_input.job_status == JobStatus.COMPLETED.value
    assert len(report_input.candidates) == 2
    assert len(report_input.failed_resumes) == 0
    assert report_input.candidates[0].file_name in ("candidate_0.pdf", "candidate_1.pdf")
    assert len(report_input.candidates[0].technical_questions) == 5


def test_partially_completed_job_data_extraction(data_service, db_engine):
    """Verify loading a PARTIALLY_COMPLETED job extracts both successes and failures."""
    job_id = populate_test_job(db_engine, JobStatus.PARTIALLY_COMPLETED, num_successes=1, num_failures=1)

    report_input = data_service.get_report_data(job_id)

    assert report_input.job_id == job_id
    assert report_input.job_status == JobStatus.PARTIALLY_COMPLETED.value
    assert len(report_input.candidates) == 1
    assert len(report_input.failed_resumes) == 1
    assert report_input.failed_resumes[0].file_name == "failed_0.pdf"
    assert report_input.failed_resumes[0].error_stage == "EXTRACTION"


def test_missing_job_raises_not_found(data_service):
    """Verify querying non-existent job ID raises ReportJobNotFoundError."""
    with pytest.raises(ReportJobNotFoundError):
        data_service.get_report_data(99999)


def test_created_and_processing_jobs_rejected(data_service, db_engine):
    """Verify CREATED and PROCESSING jobs raise ReportNotEligibleError."""
    job_created_id = populate_test_job(db_engine, JobStatus.CREATED, num_successes=0)
    with pytest.raises(ReportNotEligibleError):
        data_service.get_report_data(job_created_id)

    job_proc_id = populate_test_job(db_engine, JobStatus.PROCESSING, num_successes=0)
    with pytest.raises(ReportNotEligibleError):
        data_service.get_report_data(job_proc_id)


def test_job_with_zero_successful_analyses_rejected(data_service, db_engine):
    """Verify an eligible status with 0 successful analyses raises NoSuccessfulAnalysesError."""
    from database.connection import session_scope

    with session_scope(db_engine) as session:
        j_repo = JobRepository(session)
        job = j_repo.create_job(
            job_description="Valid long description for testing zero analyses case.",
            job_title="Lead Developer",
            status=JobStatus.COMPLETED,
        )
        job_id = job.id

    with pytest.raises(NoSuccessfulAnalysesError):
        data_service.get_report_data(job_id)
