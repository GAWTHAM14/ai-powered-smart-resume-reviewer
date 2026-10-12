"""Unit tests for reporting Pydantic models."""

import pytest
from pydantic import ValidationError

from reporting.models import (
    CandidateReportItem,
    FailedResumeReportItem,
    ReportInput,
    ReportOutput,
)


@pytest.fixture
def valid_candidate_dict():
    """Return a valid dictionary matching CandidateReportItem contract."""
    return {
        "resume_id": 1,
        "file_name": "alex_rivera.pdf",
        "analysis_id": "an-12345",
        "calculated_skill_match_percentage": 85,
        "llm_skill_match_percentage": 85,
        "fit_category": "Good Match",
        "justification": "Strong match on required backend skills.",
        "required_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "CI/CD"],
        "matching_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
        "missing_skills": ["CI/CD"],
        "strengths": ["Extensive Python experience", "Production containerization"],
        "improvement_areas": ["Limited explicit CI/CD experience"],
        "technical_questions": [f"Tech Q{i}" for i in range(1, 6)],  # Exactly 5
        "behavioural_questions": ["Behav Q1", "Behav Q2"],  # Exactly 2
        "warnings": [],
        "provider_name": "mock",
        "model_name": "mock-model",
        "prompt_version": "1.0.0",
        "completed_at": "2026-10-12T12:00:00Z",
    }


def test_valid_candidate_report_item(valid_candidate_dict):
    """Verify CandidateReportItem instantiates cleanly with valid values."""
    item = CandidateReportItem(**valid_candidate_dict)
    assert item.resume_id == 1
    assert item.calculated_skill_match_percentage == 85
    assert len(item.technical_questions) == 5
    assert len(item.behavioural_questions) == 2


def test_candidate_report_item_invalid_question_counts(valid_candidate_dict):
    """Verify CandidateReportItem rejects anything other than 5 technical and 2 behavioural questions."""
    # 4 technical questions instead of 5
    bad_tech = valid_candidate_dict.copy()
    bad_tech["technical_questions"] = ["Q1", "Q2", "Q3", "Q4"]
    with pytest.raises(ValidationError):
        CandidateReportItem(**bad_tech)

    # 3 behavioural questions instead of 2
    bad_behav = valid_candidate_dict.copy()
    bad_behav["behavioural_questions"] = ["B1", "B2", "B3"]
    with pytest.raises(ValidationError):
        CandidateReportItem(**bad_behav)


def test_candidate_report_item_invalid_percentage(valid_candidate_dict):
    """Verify CandidateReportItem rejects scores outside [0, 100]."""
    bad_score = valid_candidate_dict.copy()
    bad_score["calculated_skill_match_percentage"] = 105
    with pytest.raises(ValidationError):
        CandidateReportItem(**bad_score)


def test_report_input_valid(valid_candidate_dict):
    """Verify valid ReportInput instantiation and Untitled Job fallback."""
    candidate = CandidateReportItem(**valid_candidate_dict)

    # With title
    report = ReportInput(
        job_id=42,
        job_title="Senior Python Architect",
        job_description="A job description exceeding fifty characters for testing.",
        job_status="COMPLETED",
        created_at="2026-10-12T10:00:00Z",
        report_generated_at="2026-10-12T12:05:00Z",
        candidates=[candidate],
        failed_resumes=[],
    )
    assert report.display_job_title == "Senior Python Architect"

    # Blank title fallback (Refinement 6)
    report_untitled = ReportInput(
        job_id=42,
        job_title=None,
        job_description="A job description exceeding fifty characters for testing.",
        job_status="COMPLETED",
        created_at="2026-10-12T10:00:00Z",
        report_generated_at="2026-10-12T12:05:00Z",
        candidates=[candidate],
    )
    assert report_untitled.display_job_title == "Untitled Job"


def test_report_input_empty_candidates_rejected():
    """Verify ReportInput rejects empty candidates list."""
    with pytest.raises(ValidationError):
        ReportInput(
            job_id=42,
            job_title="DevOps Lead",
            job_description="Valid long job description for testing.",
            job_status="COMPLETED",
            created_at="2026-10-12T10:00:00Z",
            report_generated_at="2026-10-12T12:05:00Z",
            candidates=[],  # Empty candidates rejected
        )


def test_report_output_consistency_validation():
    """Verify ReportOutput enforces binary consistency per refinement 3."""
    valid_pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

    # Valid
    out = ReportOutput(
        file_name="resume_review_report_job_1.pdf",
        mime_type="application/pdf",
        content=valid_pdf_bytes,
        byte_size=len(valid_pdf_bytes),
        generated_at="2026-10-12T12:00:00Z",
    )
    assert out.byte_size == len(valid_pdf_bytes)

    # Size mismatch
    with pytest.raises(ValidationError):
        ReportOutput(
            file_name="report.pdf",
            content=valid_pdf_bytes,
            byte_size=9999,  # Mismatch
            generated_at="2026-10-12T12:00:00Z",
        )

    # Non-PDF signature
    with pytest.raises(ValidationError):
        bad_bytes = b"NOT_A_PDF_STREAM"
        ReportOutput(
            file_name="report.pdf",
            content=bad_bytes,
            byte_size=len(bad_bytes),
            generated_at="2026-10-12T12:00:00Z",
        )

    # Invalid extension
    with pytest.raises(ValidationError):
        ReportOutput(
            file_name="report.txt",  # Must end with .pdf
            content=valid_pdf_bytes,
            byte_size=len(valid_pdf_bytes),
            generated_at="2026-10-12T12:00:00Z",
        )
