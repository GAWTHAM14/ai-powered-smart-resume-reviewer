"""Unit tests for Pydantic input and output contracts (ai/models.py)."""

import pytest
from pydantic import ValidationError

from ai.enums import AnalysisStatus, FitCategory
from ai.models import (
    LLMRawAnalysisResponse,
    ResumeAnalysisRequest,
    ResumeAnalysisResult,
)

SAMPLE_JD = "Senior Python Engineer needed with 5+ years building scalable distributed web services and APIs using FastAPI and PostgreSQL."
SAMPLE_RESUME = (
    "Alex Mercer - Senior Software Engineer\n"
    "Experience: 6 years developing microservices in Python, FastAPI, and Docker.\n"
    "Architected high-throughput data processing systems using PostgreSQL and Redis."
)


def test_valid_resume_analysis_request():
    """Test valid request creation with string and integer IDs."""
    req = ResumeAnalysisRequest(
        analysis_id="an-1001",
        job_id=42,
        resume_id="res-502",
        file_name="alex_mercer_resume.pdf",
        job_description=SAMPLE_JD,
        resume_text=SAMPLE_RESUME,
        technical_question_count=5,
        behavioural_question_count=2,
    )
    assert req.analysis_id == "an-1001"
    assert req.job_id == 42
    assert req.resume_id == "res-502"
    assert req.file_name == "alex_mercer_resume.pdf"
    assert req.technical_question_count == 5
    assert req.behavioural_question_count == 2


def test_request_empty_or_blank_id_validation():
    """Test that empty or blank IDs raise validation errors."""
    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="   ",
            job_id=1,
            resume_id=2,
            file_name="resume.pdf",
            job_description=SAMPLE_JD,
            resume_text=SAMPLE_RESUME,
        )

    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="an-1",
            job_id=0,
            resume_id=2,
            file_name="resume.pdf",
            job_description=SAMPLE_JD,
            resume_text=SAMPLE_RESUME,
        )


def test_request_short_or_empty_job_description():
    """Test that short Job Descriptions (<50 chars) are rejected."""
    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="an-1",
            job_id=1,
            resume_id=2,
            file_name="resume.pdf",
            job_description="Too short JD",
            resume_text=SAMPLE_RESUME,
        )


def test_request_short_or_empty_resume_text():
    """Test that short resume texts (<100 chars) are rejected."""
    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="an-1",
            job_id=1,
            resume_id=2,
            file_name="resume.pdf",
            job_description=SAMPLE_JD,
            resume_text="Alex Mercer - Python dev with some experience.",
        )


def test_request_invalid_question_counts():
    """Test bounds on requested technical and behavioural question counts."""
    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="an-1",
            job_id=1,
            resume_id=2,
            file_name="resume.pdf",
            job_description=SAMPLE_JD,
            resume_text=SAMPLE_RESUME,
            technical_question_count=0,
        )

    with pytest.raises(ValidationError):
        ResumeAnalysisRequest(
            analysis_id="an-1",
            job_id=1,
            resume_id=2,
            file_name="resume.pdf",
            job_description=SAMPLE_JD,
            resume_text=SAMPLE_RESUME,
            behavioural_question_count=6,
        )


def test_raw_llm_response_validation():
    """Test validation of raw LLM structured output schema."""
    raw = LLMRawAnalysisResponse(
        required_skills=["Python", "FastAPI"],
        matching_skills=["Python"],
        missing_skills=["FastAPI"],
        strengths=["Strong Python foundation"],
        improvement_areas=["Needs FastAPI experience"],
        llm_skill_match_percentage=50,
        justification="Candidate has Python but lacks FastAPI.",
        technical_questions=["Q1", "Q2", "Q3", "Q4", "Q5"],
        behavioural_questions=["B1", "B2"],
        warnings=[],
    )
    assert raw.llm_skill_match_percentage == 50
    assert len(raw.technical_questions) == 5

    with pytest.raises(ValidationError):
        LLMRawAnalysisResponse(
            llm_skill_match_percentage=150,
            justification="Test",
        )


def test_valid_resume_analysis_result_serialization():
    """Test that ResumeAnalysisResult serializes cleanly to dict and JSON."""
    result = ResumeAnalysisResult(
        analysis_id="an-99",
        job_id=10,
        resume_id="res-20",
        file_name="candidate.pdf",
        status=AnalysisStatus.COMPLETED,
        required_skills=["Python", "Docker"],
        matching_skills=["Python"],
        missing_skills=["Docker"],
        strengths=["Strong Python"],
        improvement_areas=["Docker missing"],
        calculated_skill_match_percentage=50,
        llm_skill_match_percentage=55,
        fit_category=FitCategory.AVERAGE_MATCH,
        justification="Partial alignment.",
        technical_questions=["TQ1", "TQ2", "TQ3", "TQ4", "TQ5"],
        behavioural_questions=["BQ1", "BQ2"],
        warnings=[],
        provider_name="mock",
        model_name="mock-model",
        prompt_version="resume-analysis-v1",
        completed_at="2026-10-08T14:30:00Z",
    )

    data_dict = result.model_dump()
    assert data_dict["analysis_id"] == "an-99"
    assert data_dict["fit_category"] == "Average Match"
    assert data_dict["status"] == "COMPLETED"

    json_str = result.model_dump_json()
    assert '"fit_category":"Average Match"' in json_str or '"fit_category": "Average Match"' in json_str


def test_result_invalid_fit_category_or_percentage():
    """Test validation on invalid percentage or missing mandatory fields."""
    with pytest.raises(ValidationError):
        ResumeAnalysisResult(
            analysis_id="an-1",
            job_id=1,
            resume_id=2,
            file_name="candidate.pdf",
            calculated_skill_match_percentage=105,
            llm_skill_match_percentage=50,
            fit_category=FitCategory.AVERAGE_MATCH,
            justification="Justification",
            technical_questions=["Q1", "Q2", "Q3", "Q4", "Q5"],
            behavioural_questions=["B1", "B2"],
            provider_name="mock",
            model_name="mock",
            prompt_version="v1",
        )
