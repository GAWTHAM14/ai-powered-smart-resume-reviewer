"""Unit tests for ReportService workflow and eligibility coordination."""

import pytest
from sqlalchemy import create_engine

from ai.enums import AnalysisStatus, FitCategory
from ai.models import ResumeAnalysisResult
from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from reporting.exceptions import (
    ReportJobNotFoundError,
    ReportNotEligibleError,
)
from reporting.models import ReportOutput
from reporting.report_service import ReportService
from services.job_service import JobService
from services.models import JobSummary


@pytest.fixture
def db_engine():
    """Isolated in-memory SQLite database engine."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
def report_service(db_engine):
    """Instantiate ReportService."""
    return ReportService(session_factory=db_engine)


def create_eligible_test_job(db_engine) -> int:
    """Create a fully eligible COMPLETED job in SQLite."""
    from database.connection import session_scope

    with session_scope(db_engine) as session:
        j_repo = JobRepository(session)
        r_repo = ResumeRepository(session)
        an_repo = AnalysisRepository(session)

        job = j_repo.create_job(
            job_description="Seeking a Senior Python Backend Architect with FastAPI, Docker, and PostgreSQL experience.",
            job_title="Senior Python Backend Architect",
            status=JobStatus.COMPLETED,
        )
        session.flush()

        resume = r_repo.create_resume(
            job_id=job.id,
            original_file_name="morgan_black.pdf",
            file_extension="pdf",
            file_size=2048,
            extraction_status=DBExtractionStatus.EXTRACTED,
            analysis_status=DBAnalysisStatus.COMPLETED,
        )
        session.flush()

        res = ResumeAnalysisResult(
            analysis_id="an-test-service-01",
            job_id=job.id,
            resume_id=resume.id,
            file_name=resume.original_file_name,
            status=AnalysisStatus.COMPLETED,
            calculated_skill_match_percentage=88,
            llm_skill_match_percentage=88,
            fit_category=FitCategory.GOOD_MATCH,
            justification="Candidate demonstrates production experience.",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            matching_skills=["Python", "FastAPI"],
            missing_skills=["PostgreSQL"],
            strengths=["Strong FastAPI backend architecture"],
            improvement_areas=["PostgreSQL indexing"],
            technical_questions=[f"Tech Question {i}" for i in range(1, 6)],
            behavioural_questions=["Behav Q1", "Behav Q2"],
            warnings=[],
            provider_name="mock",
            model_name="mock-model",
            prompt_version="1.0.0",
        )
        an_repo.save_analysis(res)
        return job.id


def test_generate_report_for_eligible_job(report_service, db_engine):
    """Verify end-to-end report generation returns valid ReportOutput."""
    job_id = create_eligible_test_job(db_engine)

    output = report_service.generate_report_for_job(job_id)

    assert isinstance(output, ReportOutput)
    assert output.file_name == f"resume_review_report_job_{job_id}.pdf"
    assert output.mime_type == "application/pdf"
    assert output.byte_size > 0
    assert output.content.startswith(b"%PDF")


def test_generate_report_for_missing_job(report_service):
    """Verify querying non-existent job ID raises ReportJobNotFoundError."""
    with pytest.raises(ReportJobNotFoundError):
        report_service.generate_report_for_job(99999)


def test_generate_report_for_ineligible_job(report_service, db_engine):
    """Verify generating report for a CREATED job raises ReportNotEligibleError."""
    from database.connection import session_scope

    with session_scope(db_engine) as session:
        j_repo = JobRepository(session)
        job = j_repo.create_job(
            job_description="Description exceeding fifty characters for eligibility test.",
            job_title="Position",
            status=JobStatus.CREATED,
        )
        job_id = job.id

    with pytest.raises(ReportNotEligibleError):
        report_service.generate_report_for_job(job_id)


def test_is_eligible_helper():
    """Verify ReportService.is_eligible correctly identifies allowed states."""
    # Eligible COMPLETED with analyses
    job_ok = JobSummary(
        job_id=1,
        job_title="Lead",
        job_description="JD description with sufficient length for testing.",
        status=JobStatus.COMPLETED,
        total_resumes=2,
        completed_analyses=2,
        failed_resumes=0,
        created_at="2026-10-12T00:00:00Z",
        updated_at="2026-10-12T00:00:00Z",
    )
    is_ok, reason = ReportService.is_eligible(job_ok)
    assert is_ok is True

    # Ineligible: COMPLETED but 0 completed analyses
    job_no_analyses = job_ok.model_copy(update={"completed_analyses": 0})
    is_ok2, reason2 = ReportService.is_eligible(job_no_analyses)
    assert is_ok2 is False
    assert "no completed" in reason2

    # Ineligible: CREATED
    job_created = job_ok.model_copy(update={"status": JobStatus.CREATED})
    is_ok3, reason3 = ReportService.is_eligible(job_created)
    assert is_ok3 is False
    assert "CREATED" in reason3
