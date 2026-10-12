"""Unit and integration tests for BatchAnalysisService."""

import io
import pytest
from pypdf import PageObject, PdfWriter
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from ai.analysis_service import ResumeAnalysisService
from ai.config import AISettings
from ai.enums import MockScenario
from ai.exceptions import LLMTimeoutError
from ai.providers.mock_provider import MockLLMProvider
from database.connection import session_scope
from database.enums import (
    DBAnalysisStatus,
    DBExtractionStatus,
    ErrorStage,
    JobStatus,
)
from database.initialization import init_db
from database.models import CandidateAnalysisModel, JobModel, ResumeModel
from database.repositories.job_repository import JobRepository
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from services.batch_analysis_service import BatchAnalysisService
from services.enums import ProcessingStage
from services.exceptions import (
    BatchSizeError,
    JobNotFoundError,
    JobNotProcessableError,
)
from services.models import BatchAnalysisRequest, BatchAnalysisResult


# ---------------------------------------------------------------------------
# Helpers & Fixtures
# ---------------------------------------------------------------------------

def make_synthetic_pdf(text: str) -> bytes:
    """Generate a valid, single-page PDF containing the provided text."""
    writer = PdfWriter()
    page = PageObject.create_blank_page(width=612, height=792)
    writer.add_page(page)
    metadata = {"/Title": text}
    writer.add_metadata(metadata)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def make_synthetic_txt(text: str) -> bytes:
    """Generate valid UTF-8 text bytes."""
    return text.encode("utf-8")


VALID_JD = """
We are looking for a Senior Python Developer with extensive experience in
Python, FastAPI, Docker, and PostgreSQL. Candidates should have a strong
track record of building scalable web APIs and reliable distributed backends.
"""

VALID_RESUME_TEXT = """
Alex Rivera - Senior Software Engineer
Experienced developer with 6 years in Python, FastAPI, Docker, and PostgreSQL.
Designed high-throughput microservices, streamlined CI/CD pipelines, and led
database migration projects. Strong background in automated testing and cloud deployments.
"""


@pytest.fixture
def db_engine():
    """Isolated in-memory SQLite database engine with foreign key enforcement."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
def doc_service():
    """Production DocumentProcessingService."""
    return DocumentProcessingService()


@pytest.fixture
def mock_ai_service():
    """ResumeAnalysisService configured with deterministic MockLLMProvider."""
    provider = MockLLMProvider(scenario=MockScenario.GOOD_MATCH)
    return ResumeAnalysisService(provider=provider)


@pytest.fixture
def batch_service(doc_service, mock_ai_service, db_engine):
    """Instantiate BatchAnalysisService with real services and in-memory DB."""
    return BatchAnalysisService(
        doc_service=doc_service,
        ai_service=mock_ai_service,
        session_factory=db_engine,
    )


@pytest.fixture
def created_job_id(db_engine):
    """Create a persistent JobModel in CREATED state."""
    with session_scope(db_engine) as session:
        repo = JobRepository(session)
        job = repo.create_job(
            job_description=VALID_JD,
            job_title="Senior Python Developer",
            status=JobStatus.CREATED,
        )
        session.flush()
        return job.id


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

def test_batch_size_validation(batch_service, created_job_id):
    """Verify batch sizes outside [1, 5] raise BatchSizeError."""
    # 0 files
    with pytest.raises(BatchSizeError):
        batch_service.process_batch(BatchAnalysisRequest(job_id=created_job_id, files=[]))

    # 6 files
    too_many = [
        DocumentInput(file_name=f"resume_{i}.txt", content=make_synthetic_txt(VALID_RESUME_TEXT))
        for i in range(6)
    ]
    with pytest.raises(BatchSizeError):
        batch_service.process_batch(BatchAnalysisRequest(job_id=created_job_id, files=too_many))


def test_job_not_found_raises_error(batch_service):
    """Verify non-existent job ID raises JobNotFoundError."""
    req = BatchAnalysisRequest(
        job_id=99999,
        files=[
            DocumentInput(
                file_name="resume.txt",
                content=make_synthetic_txt(VALID_RESUME_TEXT),
            )
        ],
    )
    with pytest.raises(JobNotFoundError):
        batch_service.process_batch(req)


def test_job_not_processable_raises_error(batch_service, db_engine):
    """Verify non-CREATED job status (e.g. COMPLETED or PROCESSING) is rejected."""
    with session_scope(db_engine) as session:
        repo = JobRepository(session)
        job = repo.create_job(
            job_description=VALID_JD,
            job_title="Lead Architect",
            status=JobStatus.COMPLETED,
        )
        job_id = job.id

    req = BatchAnalysisRequest(
        job_id=job_id,
        files=[
            DocumentInput(
                file_name="resume.txt",
                content=make_synthetic_txt(VALID_RESUME_TEXT),
            )
        ],
    )
    with pytest.raises(JobNotProcessableError):
        batch_service.process_batch(req)


def test_single_valid_resume_batch_completes(batch_service, created_job_id, db_engine):
    """Verify batch with 1 valid resume completes and transitions job to COMPLETED."""
    file = DocumentInput(
        file_name="alex_rivera.txt",
        content=make_synthetic_txt(VALID_RESUME_TEXT),
    )
    request = BatchAnalysisRequest(job_id=created_job_id, files=[file])

    result = batch_service.process_batch(request)

    assert isinstance(result, BatchAnalysisResult)
    assert result.job_id == created_job_id
    assert result.total_count == 1
    assert result.successful_count == 1
    assert result.failed_count == 0
    assert len(result.successful_resume_ids) == 1
    assert len(result.failed_items) == 0
    assert result.final_job_status == JobStatus.COMPLETED
    assert len(result.analyses) == 1
    assert result.analyses[0].calculated_skill_match_percentage == 80

    # Verify database state
    with session_scope(db_engine) as session:
        job = session.get(JobModel, created_job_id)
        assert job.status == JobStatus.COMPLETED.value
        assert len(job.resumes) == 1
        assert job.resumes[0].extraction_status == DBExtractionStatus.EXTRACTED.value
        assert job.resumes[0].analysis_status == DBAnalysisStatus.COMPLETED.value

        analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(analyses) == 1
        assert analyses[0].job_id == created_job_id


def test_multiple_valid_resumes_batch_completes(batch_service, created_job_id, db_engine):
    """Verify batch with 3 valid resumes completes with all successful."""
    files = [
        DocumentInput(
            file_name=f"candidate_{i}.txt",
            content=make_synthetic_txt(VALID_RESUME_TEXT + f" Candidate Index {i}"),
        )
        for i in range(3)
    ]
    request = BatchAnalysisRequest(job_id=created_job_id, files=files)

    result = batch_service.process_batch(request)

    assert result.total_count == 3
    assert result.successful_count == 3
    assert result.failed_count == 0
    assert result.final_job_status == JobStatus.COMPLETED
    assert len(result.analyses) == 3

    # Check database persistence
    with session_scope(db_engine) as session:
        analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(analyses) == 3


def test_one_extraction_failure_in_batch(batch_service, created_job_id, db_engine):
    """Verify an invalid file (unsupported extension) fails without breaking valid resumes."""
    valid_file = DocumentInput(
        file_name="valid.txt",
        content=make_synthetic_txt(VALID_RESUME_TEXT),
    )
    invalid_file = DocumentInput(
        file_name="corrupt.docx",  # Unsupported extension
        content=b"some binary docx content",
    )
    request = BatchAnalysisRequest(job_id=created_job_id, files=[valid_file, invalid_file])

    result = batch_service.process_batch(request)

    assert result.total_count == 2
    assert result.successful_count == 1
    assert result.failed_count == 1
    assert result.final_job_status == JobStatus.PARTIALLY_COMPLETED

    # Verify failure diagnostic
    failed_item = result.failed_items[0]
    assert failed_item.file_name == "corrupt.docx"
    assert failed_item.processing_stage == ProcessingStage.FILE_VALIDATION.value
    assert failed_item.error_code == "UNSUPPORTED_FILE_TYPE"
    assert "Only .pdf and .txt" in failed_item.error_message

    # Verify database state: only 1 candidate_analysis row created
    with session_scope(db_engine) as session:
        analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(analyses) == 1

        resumes = list(session.scalars(select(ResumeModel).order_by(ResumeModel.id)).all())
        assert len(resumes) == 2
        # First resume: COMPLETED
        assert resumes[0].analysis_status == DBAnalysisStatus.COMPLETED.value
        # Second resume: VALIDATION_FAILED, error logged
        assert resumes[1].extraction_status == DBExtractionStatus.VALIDATION_FAILED.value
        assert resumes[1].error_stage == ErrorStage.VALIDATION.value


def test_one_ai_failure_in_batch(batch_service, created_job_id, db_engine, mocker):
    """Verify an AI failure is isolated to that resume and records failure safely."""
    f1 = DocumentInput(file_name="r1.txt", content=make_synthetic_txt(VALID_RESUME_TEXT))
    f2 = DocumentInput(file_name="r2.txt", content=make_synthetic_txt(VALID_RESUME_TEXT))

    # Mock ai_service to succeed for first call, fail with timeout on second
    real_analyze = batch_service.ai_service.analyze
    call_count = 0

    def mock_analyze(req):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise LLMTimeoutError("Simulated LLM call exceeded 30s timeout.")
        return real_analyze(req)

    mocker.patch.object(batch_service.ai_service, "analyze", side_effect=mock_analyze)

    request = BatchAnalysisRequest(job_id=created_job_id, files=[f1, f2])
    result = batch_service.process_batch(request)

    assert result.total_count == 2
    assert result.successful_count == 1
    assert result.failed_count == 1
    assert result.final_job_status == JobStatus.PARTIALLY_COMPLETED

    # Check failure details
    failed = result.failed_items[0]
    assert failed.file_name == "r2.txt"
    assert failed.processing_stage == ProcessingStage.AI_REQUEST.value
    assert failed.error_code == "LLM_TIMEOUT"

    # Verify that the failed resume did NOT create candidate_analyses row
    with session_scope(db_engine) as session:
        analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(analyses) == 1

        failed_resume = session.get(ResumeModel, failed.resume_id)
        assert failed_resume.analysis_status == DBAnalysisStatus.FAILED.value
        assert failed_resume.error_stage == ErrorStage.AI_ANALYSIS.value
        assert "timed out" in failed_resume.error_message


def test_all_failures_in_batch_sets_job_to_failed(batch_service, created_job_id, db_engine):
    """Verify that when all resumes fail, final job status is FAILED."""
    f1 = DocumentInput(file_name="empty.txt", content=b"")  # Empty file error
    f2 = DocumentInput(file_name="huge.pdf", content=b"x" * (6 * 1024 * 1024))  # Too large
    request = BatchAnalysisRequest(job_id=created_job_id, files=[f1, f2])

    result = batch_service.process_batch(request)

    assert result.total_count == 2
    assert result.successful_count == 0
    assert result.failed_count == 2
    assert result.final_job_status == JobStatus.FAILED

    with session_scope(db_engine) as session:
        job = session.get(JobModel, created_job_id)
        assert job.status == JobStatus.FAILED.value
        analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(analyses) == 0


def test_no_raw_resume_text_in_failure_output(batch_service, created_job_id):
    """Verify that sensitive resume text is never leaked into failed_items messages."""
    sensitive_text = "CONFIDENTIAL CANDIDATE SALARY 250000 SOCIAL SECURITY 000-11-2222"
    bad_file = DocumentInput(
        file_name="corrupt.xyz",
        content=sensitive_text.encode("utf-8"),
    )
    request = BatchAnalysisRequest(job_id=created_job_id, files=[bad_file])

    result = batch_service.process_batch(request)
    failed = result.failed_items[0]

    assert "CONFIDENTIAL" not in failed.error_message
    assert "250000" not in failed.error_message
    assert "000-11-2222" not in failed.error_message


def test_persistence_failure_handling(batch_service, created_job_id, db_engine, mocker):
    """Verify that persistence failure marks resume as failed and does not count as success (Refinement 8)."""
    file = DocumentInput(
        file_name="test.txt",
        content=make_synthetic_txt(VALID_RESUME_TEXT),
    )
    request = BatchAnalysisRequest(job_id=created_job_id, files=[file])

    # Mock save_analysis to raise ValueError (simulating DB mapping rejection)
    mocker.patch(
        "database.repositories.analysis_repository.AnalysisRepository.save_analysis",
        side_effect=ValueError("Simulated persistence error"),
    )

    result = batch_service.process_batch(request)

    assert result.total_count == 1
    assert result.successful_count == 0
    assert result.failed_count == 1
    assert result.final_job_status == JobStatus.FAILED

    failed = result.failed_items[0]
    assert failed.processing_stage == ProcessingStage.PERSISTENCE.value
    assert failed.error_code == "PERSISTENCE_ERROR"
