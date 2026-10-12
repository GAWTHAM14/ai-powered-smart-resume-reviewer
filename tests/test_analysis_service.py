"""Unit tests for the end-to-end ResumeAnalysisService (ai/analysis_service.py)."""

import pytest

from ai.analysis_service import ResumeAnalysisService
from ai.enums import AnalysisStatus, FitCategory, MockScenario
from ai.exceptions import (
    AIConfigurationError,
    EmptyLLMResponseError,
    InvalidLLMResponseError,
    LLMTimeoutError,
)
from ai.models import ResumeAnalysisRequest
from ai.providers.base import LLMProvider, LLMProviderResponse
from ai.providers.gep_provider import GEPLLMProvider
from ai.providers.mock_provider import MockLLMProvider

SAMPLE_JD = "Senior Python Engineer needed with 5+ years building scalable distributed web services and APIs using FastAPI and PostgreSQL."
SAMPLE_RESUME = (
    "Alex Mercer - Senior Software Engineer\n"
    "Experience: 6 years developing microservices in Python, FastAPI, and Docker.\n"
    "Architected high-throughput data processing systems using PostgreSQL and Redis."
)


def _make_request(analysis_id="an-test-1") -> ResumeAnalysisRequest:
    return ResumeAnalysisRequest(
        analysis_id=analysis_id,
        job_id="job-101",
        resume_id="res-202",
        file_name="alex_mercer.pdf",
        job_description=SAMPLE_JD,
        resume_text=SAMPLE_RESUME,
        technical_question_count=5,
        behavioural_question_count=2,
    )


def test_service_good_match_scenario():
    """Verify end-to-end execution of Good Match scenario."""
    provider = MockLLMProvider(scenario=MockScenario.GOOD_MATCH)
    service = ResumeAnalysisService(provider=provider)

    result = service.analyze(_make_request())

    assert result.status == AnalysisStatus.COMPLETED
    assert result.calculated_skill_match_percentage == 80
    assert result.fit_category == FitCategory.GOOD_MATCH
    assert result.provider_name == "mock"
    assert len(result.technical_questions) == 5
    assert len(result.behavioural_questions) == 2
    assert result.prompt_version == "resume-analysis-v1"
    assert result.completed_at is not None


def test_service_average_match_scenario():
    """Verify end-to-end execution of Average Match scenario."""
    provider = MockLLMProvider(scenario=MockScenario.AVERAGE_MATCH)
    service = ResumeAnalysisService(provider=provider)

    result = service.analyze(_make_request())

    assert result.status == AnalysisStatus.COMPLETED
    assert 50 <= result.calculated_skill_match_percentage <= 74
    assert result.fit_category == FitCategory.AVERAGE_MATCH


def test_service_poor_match_scenario():
    """Verify end-to-end execution of Poor Match scenario."""
    provider = MockLLMProvider(scenario=MockScenario.POOR_MATCH)
    service = ResumeAnalysisService(provider=provider)

    result = service.analyze(_make_request())

    assert result.status == AnalysisStatus.COMPLETED
    assert result.calculated_skill_match_percentage == 20
    assert result.fit_category == FitCategory.POOR_MATCH


def test_service_malformed_response_raises_error():
    """Verify service propagates InvalidLLMResponseError when mock returns unparseable JSON."""
    provider = MockLLMProvider(scenario=MockScenario.MALFORMED)
    service = ResumeAnalysisService(provider=provider)

    with pytest.raises(InvalidLLMResponseError):
        service.analyze(_make_request())


def test_service_empty_response_raises_error():
    """Verify service propagates EmptyLLMResponseError on empty provider output."""
    provider = MockLLMProvider(scenario="empty-response")
    service = ResumeAnalysisService(provider=provider)

    with pytest.raises(EmptyLLMResponseError):
        service.analyze(_make_request())


def test_service_empty_required_skills_fallback():
    """Verify service handles empty required_skills by falling back to LLM semantic score and adding warning."""
    provider = MockLLMProvider(scenario=MockScenario.EMPTY_REQUIRED_SKILLS)
    service = ResumeAnalysisService(provider=provider)

    result = service.analyze(_make_request())

    assert result.status == AnalysisStatus.COMPLETED
    assert result.calculated_skill_match_percentage == 72
    assert result.fit_category == FitCategory.AVERAGE_MATCH
    assert any("fell back to LLM semantic estimate" in w for w in result.warnings)


def test_service_provider_timeout_handling():
    """Verify LLMTimeoutError is propagated cleanly when provider times out."""

    class TimeoutProvider(LLMProvider):
        @property
        def provider_name(self) -> str:
            return "timeout-mock"

        @property
        def model_name(self) -> str:
            return "mock-timeout"

        def generate(self, system_prompt: str, user_prompt: str) -> LLMProviderResponse:
            raise LLMTimeoutError("Request timed out after 30.0s")

    service = ResumeAnalysisService(provider=TimeoutProvider())
    with pytest.raises(LLMTimeoutError):
        service.analyze(_make_request())


def test_gep_provider_missing_credentials_raises_configuration_error():
    """Verify GEPLLMProvider raises AIConfigurationError when LLM_API_KEY is omitted."""
    gep_provider = GEPLLMProvider()
    gep_provider.settings.llm_api_key = None

    with pytest.raises(AIConfigurationError) as exc_info:
        gep_provider.generate("system", "user")
    assert "LLM_API_KEY is not configured" in str(exc_info.value)
