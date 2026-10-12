"""Unit tests for SQLAlchemy database models, schema constraints, and cascades."""

from datetime import datetime, timezone
import pytest
from sqlalchemy.exc import IntegrityError

from database.connection import create_database_engine, create_session_factory
from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus
from database.initialization import init_db
from database.models import CandidateAnalysisModel, JobModel, ResumeModel


@pytest.fixture
def db_session():
    """Provide an isolated, in-memory SQLite database session for model testing."""
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    session_factory = create_session_factory(engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def test_job_model_creation(db_session):
    """Verify JobModel fields, default status (CREATED), and timestamps."""
    job = JobModel(
        job_title="Senior Python Architect",
        job_description="Responsible for designing scalable microservices in Python.",
    )
    db_session.add(job)
    db_session.commit()

    assert job.id is not None
    assert job.status == JobStatus.CREATED.value
    assert job.created_at is not None
    assert job.updated_at is not None


def test_resume_model_creation_and_privacy_structure(db_session):
    """Verify ResumeModel initial statuses (NOT_STARTED) and absence of raw resume text columns."""
    job = JobModel(job_description="Test Job Description for testing.")
    db_session.add(job)
    db_session.commit()

    resume = ResumeModel(
        job_id=job.id,
        original_file_name="alex_rivera.pdf",
        file_extension=".pdf",
        file_size=102400,
    )
    db_session.add(resume)
    db_session.commit()

    assert resume.id is not None
    assert resume.extraction_status == DBExtractionStatus.NOT_STARTED.value
    assert resume.analysis_status == DBAnalysisStatus.NOT_STARTED.value
    assert resume.error_stage is None
    assert resume.error_message is None

    # Privacy verification: Ensure no column exists for raw text or file bytes
    columns = [c.name for c in ResumeModel.__table__.columns]
    assert "resume_text" not in columns
    assert "extracted_text" not in columns
    assert "content_bytes" not in columns
    assert "raw_bytes" not in columns


def test_foreign_key_constraint_enforced(db_session):
    """Verify foreign key constraint failure when associating resume with non-existent job."""
    resume = ResumeModel(
        job_id=9999,  # Non-existent job ID
        original_file_name="orphan.pdf",
        file_extension=".pdf",
        file_size=500,
    )
    db_session.add(resume)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_cascading_delete_removes_resumes_and_analyses(db_session):
    """Verify deleting a job cascades to remove associated resumes and candidate analyses."""
    job = JobModel(job_description="Job with cascading relations.")
    db_session.add(job)
    db_session.commit()

    resume = ResumeModel(
        job_id=job.id,
        original_file_name="candidate.pdf",
        file_extension=".pdf",
        file_size=2048,
    )
    db_session.add(resume)
    db_session.commit()

    analysis = CandidateAnalysisModel(
        analysis_id="an-cascade-01",
        job_id=job.id,
        resume_id=resume.id,
        status="COMPLETED",
        skill_match_percentage=80,
        llm_skill_match_percentage=80,
        fit_category="Good Match",
        justification="Strong technical match.",
        required_skills=["Python", "FastAPI"],
        matching_skills=["Python", "FastAPI"],
        missing_skills=[],
        strengths=["Solid background"],
        improvement_areas=[],
        technical_questions=["Q1", "Q2", "Q3", "Q4", "Q5"],
        behavioural_questions=["B1", "B2"],
        warnings=[],
        provider_name="mock",
        model_name="mock-model",
        prompt_version="resume-analysis-v1",
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(analysis)
    db_session.commit()

    job_id = job.id
    resume_id = resume.id
    analysis_pk = analysis.id

    # Delete parent job
    db_session.delete(job)
    db_session.commit()
    db_session.expunge_all()

    # Resumes and candidate_analyses should be purged
    assert db_session.get(JobModel, job_id) is None
    assert db_session.get(ResumeModel, resume_id) is None
    assert db_session.get(CandidateAnalysisModel, analysis_pk) is None


def test_json_columns_round_trip(db_session):
    """Verify JSON columns properly store and retrieve Python lists."""
    job = JobModel(job_description="Job for JSON round-trip testing.")
    db_session.add(job)
    db_session.commit()

    resume = ResumeModel(
        job_id=job.id,
        original_file_name="json_test.pdf",
        file_extension=".pdf",
        file_size=1000,
    )
    db_session.add(resume)
    db_session.commit()

    skills_list = ["C++", "C#", ".NET", "Node.js", "Python"]
    analysis = CandidateAnalysisModel(
        analysis_id="an-json-01",
        job_id=job.id,
        resume_id=resume.id,
        status="COMPLETED",
        skill_match_percentage=100,
        llm_skill_match_percentage=100,
        fit_category="Good Match",
        justification="All matched.",
        required_skills=skills_list,
        matching_skills=skills_list,
        missing_skills=[],
        strengths=["Comprehensive mastery"],
        improvement_areas=[],
        technical_questions=["Q1", "Q2", "Q3", "Q4", "Q5"],
        behavioural_questions=["B1", "B2"],
        warnings=[],
        provider_name="mock",
        model_name="mock-model",
        prompt_version="resume-analysis-v1",
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(analysis)
    db_session.commit()

    # Re-query
    loaded = db_session.get(CandidateAnalysisModel, analysis.id)
    assert isinstance(loaded.required_skills, list)
    assert loaded.required_skills == skills_list
    assert loaded.technical_questions == ["Q1", "Q2", "Q3", "Q4", "Q5"]
