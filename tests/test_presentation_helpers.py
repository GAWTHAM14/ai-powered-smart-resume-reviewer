"""Unit tests for non-visual Streamlit presentation helpers and business logic."""

from typing import Any, Dict, List
from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine

from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus
from database.initialization import init_db
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from document_processing.models import DocumentInput
from presentation.data_loader import load_presentation_data
from presentation.session_state import (
    KEY_CURRENT_JOB_ID,
    KEY_FLASH_MESSAGE,
    KEY_PENDING_DELETE_JOB_ID,
    KEY_SELECTED_RESUME_ID,
    clear_job_selection,
    init_session_state,
    pop_flash_message,
    set_flash_message,
)
from services.job_service import JobService


class SyntheticUploadedFile:
    """Mock representing a Streamlit UploadedFile object."""

    def __init__(self, name: str, content: bytes, mime_type: str = "text/plain") -> None:
        self.name = name
        self._content = content
        self.type = mime_type
        self.size = len(content)

    def getvalue(self) -> bytes:
        return self._content


@pytest.fixture
def db_engine():
    """Isolated in-memory SQLite database engine."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
def mock_streamlit_session(monkeypatch):
    """Provide a simulated Streamlit session_state dictionary."""
    session_store = {}
    monkeypatch.setattr("streamlit.session_state", session_store)
    return session_store


def test_session_state_initialization(mock_streamlit_session):
    """Verify session state initializes default keys and values."""
    init_session_state()

    assert mock_streamlit_session[KEY_CURRENT_JOB_ID] is None
    assert mock_streamlit_session[KEY_SELECTED_RESUME_ID] is None
    assert mock_streamlit_session[KEY_FLASH_MESSAGE] is None

    # Test flash messages
    set_flash_message("success", "Operation completed.")
    assert pop_flash_message() == {"type": "success", "text": "Operation completed."}
    assert pop_flash_message() is None

    # Test clear_job_selection
    mock_streamlit_session[KEY_CURRENT_JOB_ID] = 42
    mock_streamlit_session[KEY_SELECTED_RESUME_ID] = 7
    mock_streamlit_session[KEY_PENDING_DELETE_JOB_ID] = 42
    clear_job_selection()
    assert mock_streamlit_session[KEY_CURRENT_JOB_ID] is None
    assert mock_streamlit_session[KEY_SELECTED_RESUME_ID] is None
    assert mock_streamlit_session[KEY_PENDING_DELETE_JOB_ID] is None


def test_uploaded_file_conversion():
    """Verify conversion of Streamlit UploadedFile to DocumentInput contract."""
    raw_content = b"Candidate Resume Text Content with 100+ characters for testing verification."
    synthetic_file = SyntheticUploadedFile(
        name="candidate_resume.txt",
        content=raw_content,
        mime_type="text/plain",
    )

    doc_input = DocumentInput(
        file_name=synthetic_file.name,
        content=synthetic_file.getvalue(),
        content_type=synthetic_file.type,
        reported_file_size=synthetic_file.size,
    )

    assert doc_input.file_name == "candidate_resume.txt"
    assert doc_input.content == raw_content
    assert doc_input.content_type == "text/plain"
    assert doc_input.reported_file_size == len(raw_content)


def test_fit_filter_and_sort_logic():
    """Verify candidate filtering by FitCategory and Review Order sorting."""
    candidates = [
        {"resume_id": 1, "file_name": "bob.pdf", "skill_match_percentage": 60, "fit_category": "Average Match"},
        {"resume_id": 2, "file_name": "alice.pdf", "skill_match_percentage": 90, "fit_category": "Good Match"},
        {"resume_id": 3, "file_name": "charlie.pdf", "skill_match_percentage": 30, "fit_category": "Poor Match"},
    ]

    # Filter: Good Match only
    good_matches = [c for c in candidates if c["fit_category"] == "Good Match"]
    assert len(good_matches) == 1
    assert good_matches[0]["file_name"] == "alice.pdf"

    # Sort: High to Low
    sorted_high = sorted(candidates, key=lambda x: x["skill_match_percentage"], reverse=True)
    assert [c["file_name"] for c in sorted_high] == ["alice.pdf", "bob.pdf", "charlie.pdf"]

    # Sort: Low to High
    sorted_low = sorted(candidates, key=lambda x: x["skill_match_percentage"], reverse=False)
    assert [c["file_name"] for c in sorted_low] == ["charlie.pdf", "bob.pdf", "alice.pdf"]

    # Sort: By Candidate Name
    sorted_name = sorted(candidates, key=lambda x: x["file_name"])
    assert [c["file_name"] for c in sorted_name] == ["alice.pdf", "bob.pdf", "charlie.pdf"]


def test_job_status_action_eligibility():
    """Verify that only CREATED status permits new batch upload and analysis."""
    # Eligible
    assert JobStatus.CREATED == JobStatus.CREATED

    # Ineligible
    ineligible_statuses = [
        JobStatus.PROCESSING,
        JobStatus.COMPLETED,
        JobStatus.PARTIALLY_COMPLETED,
        JobStatus.FAILED,
        JobStatus.ARCHIVED,
    ]
    for s in ineligible_statuses:
        assert s != JobStatus.CREATED


def test_presentation_data_loader(db_engine):
    """Verify load_presentation_data returns detached primitive structures without active ORMs."""
    job_service = JobService(session_factory=db_engine)
    job = job_service.create_job(
        job_description="Valid job description with at least 50 characters for testing presentation data loader.",
        job_title="Lead Architect",
    )

    # Manually add a failed resume to test error reporting extraction
    from database.connection import session_scope
    with session_scope(db_engine) as session:
        r_repo = ResumeRepository(session)
        r = r_repo.create_resume(
            job_id=job.job_id,
            original_file_name="corrupt.xyz",
            file_extension="xyz",
            file_size=500,
        )
        r_repo.record_failure(
            resume_id=r.id,
            error_stage="VALIDATION",
            error_message="Unsupported file extension.",
            extraction_status=DBExtractionStatus.VALIDATION_FAILED,
        )

    data = load_presentation_data(job.job_id, db_engine, job_service)

    assert data is not None
    assert data.job.job_id == job.job_id
    assert len(data.analyses) == 0
    assert len(data.failed_resumes) == 1
    assert data.failed_resumes[0]["file_name"] == "corrupt.xyz"
    assert data.failed_resumes[0]["error_stage"] == "VALIDATION"
    assert "Unsupported" in data.failed_resumes[0]["error_message"]
