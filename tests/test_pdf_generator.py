"""Unit tests for PdfReportGenerator and safe formatting."""

import pytest

from reporting.models import CandidateReportItem, FailedResumeReportItem, ReportInput, ReportOutput
from reporting.pdf_generator import PdfReportGenerator, safe_text


@pytest.fixture
def sample_candidate():
    """Return a valid CandidateReportItem with special characters for escaping test."""
    return CandidateReportItem(
        resume_id=1,
        file_name="jordan_lee_<special>&_resume.pdf",
        analysis_id="an-test-01",
        calculated_skill_match_percentage=85,
        llm_skill_match_percentage=85,
        fit_category="Good Match",
        justification="Strong experience with C++ & Python <backend> architectures.",
        required_skills=["C++", "Python", "FastAPI", "PostgreSQL", "CI/CD & Docker"],
        matching_skills=["C++", "Python", "FastAPI", "CI/CD & Docker"],
        missing_skills=["PostgreSQL"],
        strengths=["High throughput microservices & systems design"],
        improvement_areas=["PostgreSQL query plans <indexing>"],
        technical_questions=[
            "Explain how C++ memory management compares to Python's GC.",
            "How do you configure Docker & CI/CD workflows for zero downtime?",
            "What techniques optimize async endpoints in FastAPI <latency>?",
            "How do you handle schema migrations across distributed databases?",
            "Describe your strategy for automated integration testing.",
        ],
        behavioural_questions=[
            "Describe a time you resolved a technical disagreement & aligned stakeholders.",
            "Tell me about a high-pressure production incident you diagnosed.",
        ],
        warnings=["Ambiguous graduation date in resume text."],
        provider_name="mock",
        model_name="mock-model",
        prompt_version="1.0.0",
        completed_at="2026-10-12T12:00:00Z",
    )


@pytest.fixture
def pdf_generator():
    """Instantiate PdfReportGenerator."""
    return PdfReportGenerator()


def test_safe_text_escaping():
    """Verify safe_text escapes XML sensitive entities (<, >, &, \", ')."""
    raw = "Skills: C++ & Python <FastAPI> \"quoted\" 'single'"
    escaped = safe_text(raw)
    assert "&amp;" in escaped
    assert "&lt;" in escaped
    assert "&gt;" in escaped
    assert "&quot;" in escaped
    assert "&apos;" in escaped
    assert "<" not in escaped
    assert ">" not in escaped


def test_single_candidate_pdf_generation(pdf_generator, sample_candidate):
    """Verify single candidate report produces valid PDF in memory with correct signature."""
    report_input = ReportInput(
        job_id=10,
        job_title="Senior Systems Engineer",
        job_description="Seeking a Senior Systems Engineer with C++ & Python experience for high scale backends.",
        job_status="COMPLETED",
        created_at="2026-10-12T08:00:00Z",
        report_generated_at="2026-10-12T09:00:00Z",
        candidates=[sample_candidate],
        failed_resumes=[],
    )

    output = pdf_generator.generate(report_input)

    assert isinstance(output, ReportOutput)
    assert output.file_name == "resume_review_report_job_10.pdf"
    assert output.mime_type == "application/pdf"
    assert output.byte_size > 0
    assert output.content.startswith(b"%PDF")
    assert len(output.content) == output.byte_size


def test_multi_candidate_with_failures_pdf_generation(pdf_generator, sample_candidate):
    """Verify multi-candidate report with failure section produces valid PDF."""
    c2 = sample_candidate.model_copy(
        update={
            "resume_id": 2,
            "file_name": "taylor_vance.pdf",
            "calculated_skill_match_percentage": 92,
            "fit_category": "Good Match",
        }
    )

    fail_item = FailedResumeReportItem(
        resume_id=3,
        file_name="corrupted_file.pdf",
        extraction_status="EXTRACTION_FAILED",
        analysis_status="NOT_STARTED",
        error_stage="EXTRACTION",
        error_message="Document is corrupted and could not be parsed.",
    )

    report_input = ReportInput(
        job_id=12,
        job_title="Lead Architect",
        job_description="Extensive JD description with multi-paragraph requirements for system design and architecture.",
        job_status="PARTIALLY_COMPLETED",
        created_at="2026-10-12T08:00:00Z",
        report_generated_at="2026-10-12T09:00:00Z",
        candidates=[sample_candidate, c2],
        failed_resumes=[fail_item],
    )

    output = pdf_generator.generate(report_input)

    assert output.file_name == "resume_review_report_job_12.pdf"
    assert output.byte_size > 0
    assert output.content.startswith(b"%PDF")


def test_untitled_job_and_long_jd_handling(pdf_generator, sample_candidate):
    """Verify untitled job and long JD text wrap without errors."""
    long_jd = "Repeat JD requirements. " * 100
    report_input = ReportInput(
        job_id=99,
        job_title="",  # Blank title -> Untitled Job
        job_description=long_jd,
        job_status="COMPLETED",
        created_at="2026-10-12T08:00:00Z",
        report_generated_at="2026-10-12T09:00:00Z",
        candidates=[sample_candidate],
    )

    output = pdf_generator.generate(report_input)
    assert output.file_name == "resume_review_report_job_99.pdf"
    assert output.byte_size > 0
    assert output.content.startswith(b"%PDF")
