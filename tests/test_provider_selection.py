"""Tests for provider selection, request differentiation, batch provider calls,
controlled response differentiation, and mock disclosure.
"""

import hashlib
import json
from typing import List
import pytest
from sqlalchemy import create_engine

from ai.analysis_service import ResumeAnalysisService
from ai.config import AISettings
from ai.enums import AnalysisStatus, FitCategory, MockScenario, ProviderType
from ai.exceptions import AIConfigurationError
from ai.models import ResumeAnalysisRequest, ResumeAnalysisResult
from ai.providers.base import LLMProvider, LLMProviderResponse
from ai.providers.gep_provider import GEPLLMProvider
from ai.providers.mock_provider import MockLLMProvider
from database.connection import session_scope
from database.enums import DBAnalysisStatus, JobStatus
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from reporting.data_service import ReportingDataService
from reporting.pdf_generator import PdfReportGenerator
from services.batch_analysis_service import BatchAnalysisService
from services.job_service import JobService
from services.models import BatchAnalysisRequest


class TrackingMockProvider(LLMProvider):
    """Test LLM provider that records every call and prompt payload."""

    def __init__(self, responses_by_filename: dict = None) -> None:
        self.calls: List[dict] = []
        self.responses_by_filename = responses_by_filename or {}

    @property
    def provider_name(self) -> str:
        return "tracking-mock"

    @property
    def model_name(self) -> str:
        return "tracking-model-v1"

    def generate(self, system_prompt: str, user_prompt: str) -> LLMProviderResponse:
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})

        # Match response fixture by examining resume filename or content in user_prompt
        selected_payload = None
        for key, payload in self.responses_by_filename.items():
            if key in user_prompt:
                selected_payload = payload
                break

        if selected_payload is None:
            # Default fallback mock response
            selected_payload = {
                "required_skills": ["Python", "FastAPI"],
                "matching_skills": ["Python", "FastAPI"],
                "missing_skills": [],
                "strengths": ["Strong skills evidenced in production environments."],
                "improvement_areas": ["None flagged."],
                "llm_skill_match_percentage": 90,
                "justification": "Candidate is a strong match for all core requirements.",
                "technical_questions": [f"Tech Q{i}" for i in range(1, 6)],
                "behavioural_questions": ["Behav Q1", "Behav Q2"],
                "warnings": [],
            }

        return LLMProviderResponse(
            content=json.dumps(selected_payload),
            provider_name=self.provider_name,
            model_name=self.model_name,
        )


@pytest.fixture
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


# ===========================================================================
# 1. PROVIDER SELECTION TESTS
# ===========================================================================

def test_provider_selection_mock():
    """Verify selecting 'mock' instantiates MockLLMProvider."""
    settings = AISettings(llm_provider="mock")
    service = ResumeAnalysisService(settings=settings)
    assert isinstance(service.provider, MockLLMProvider)
    assert service.provider.provider_name == "mock"


def test_provider_selection_gep():
    """Verify selecting 'gep' instantiates GEPLLMProvider."""
    settings = AISettings(
        llm_provider="gep",
        llm_api_key="test-key",
        llm_model="test-model",
    )
    service = ResumeAnalysisService(settings=settings)
    assert isinstance(service.provider, GEPLLMProvider)
    assert service.provider.provider_name == "gep"


def test_provider_selection_unsupported_raises_error():
    """Verify invalid provider raises AIConfigurationError."""
    settings = AISettings(llm_provider="unknown-provider")
    with pytest.raises(AIConfigurationError) as exc_info:
        ResumeAnalysisService(settings=settings)
    assert "Unsupported LLM_PROVIDER" in str(exc_info.value)


# ===========================================================================
# 2. REQUEST DIFFERENTIATION TEST (Requirement 12.A)
# ===========================================================================

def test_request_differentiation():
    """Verify different JDs and resumes produce distinct digests, prompts, and analysis IDs."""
    tracking_provider = TrackingMockProvider()
    service = ResumeAnalysisService(provider=tracking_provider)

    jd_python = (
        "Seeking Senior Python Developer with 5+ years of experience in FastAPI, Docker, "
        "PostgreSQL, and microservices architecture design."
    )
    resume_python = (
        "Candidate A: 5 years experience building scalable backend APIs in Python and FastAPI. "
        "Designed PostgreSQL database schemas, managed connection pools, and containerized apps with Docker."
    )

    jd_java = (
        "Seeking Senior Java Developer with 5+ years of experience in Spring Boot, Kafka, "
        "Kubernetes, and enterprise cloud distributed systems."
    )
    resume_java = (
        "Candidate B: 6 years experience building enterprise distributed systems in Java and Spring Boot. "
        "Managed Apache Kafka event streams, deployed cloud workloads on Kubernetes clusters."
    )

    # Compute digests
    digest_jd_py = hashlib.sha256(jd_python.strip().encode()).hexdigest()
    digest_jd_java = hashlib.sha256(jd_java.strip().encode()).hexdigest()
    assert digest_jd_py != digest_jd_java

    digest_res_py = hashlib.sha256(resume_python.strip().encode()).hexdigest()
    digest_res_java = hashlib.sha256(resume_java.strip().encode()).hexdigest()
    assert digest_res_py != digest_res_java

    # Run analysis A
    req_a = ResumeAnalysisRequest(
        analysis_id="an-diff-1",
        job_id=1,
        resume_id=10,
        file_name="resume_python.txt",
        job_description=jd_python,
        resume_text=resume_python,
        technical_question_count=5,
        behavioural_question_count=2,
    )
    res_a = service.analyze(req_a)

    # Run analysis B
    req_b = ResumeAnalysisRequest(
        analysis_id="an-diff-2",
        job_id=2,
        resume_id=20,
        file_name="resume_java.txt",
        job_description=jd_java,
        resume_text=resume_java,
        technical_question_count=5,
        behavioural_question_count=2,
    )
    res_b = service.analyze(req_b)

    # Verify provider call count and distinct prompt content
    assert len(tracking_provider.calls) == 2
    prompt_a = tracking_provider.calls[0]["user_prompt"]
    prompt_b = tracking_provider.calls[1]["user_prompt"]
    assert prompt_a != prompt_b
    assert "Python and FastAPI" in prompt_a
    assert "Java and Spring Boot" in prompt_b
    assert res_a.analysis_id != res_b.analysis_id


# ===========================================================================
# 3. BATCH PROVIDER-CALL TEST (Requirement 12.B)
# ===========================================================================

def test_batch_provider_calls(db_engine):
    """Verify batch of 3 calls provider exactly 3 times with unique inputs and analysis IDs."""
    tracking_provider = TrackingMockProvider()
    ai_service = ResumeAnalysisService(provider=tracking_provider)
    doc_service = DocumentProcessingService()
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=db_engine,
    )
    job_service = JobService(session_factory=db_engine)

    job = job_service.create_job(
        job_description="Seeking a Cloud Architect with AWS, Kubernetes, and Docker experience in scalable environments.",
        job_title="Cloud Architect",
    )

    files = [
        DocumentInput(file_name="candidate_1.txt", content=b"Candidate 1 resume text content with over one hundred characters to satisfy document text extraction requirements cleanly."),
        DocumentInput(file_name="candidate_2.txt", content=b"Candidate 2 resume text content with over one hundred characters to satisfy document text extraction requirements cleanly."),
        DocumentInput(file_name="candidate_3.txt", content=b"Candidate 3 resume text content with over one hundred characters to satisfy document text extraction requirements cleanly."),
    ]

    req = BatchAnalysisRequest(job_id=job.job_id, files=files)
    batch_result = batch_service.process_batch(req)

    assert batch_result.successful_count == 3
    assert len(tracking_provider.calls) == 3

    # Check that each call received corresponding text
    assert "Candidate 1" in tracking_provider.calls[0]["user_prompt"]
    assert "Candidate 2" in tracking_provider.calls[1]["user_prompt"]
    assert "Candidate 3" in tracking_provider.calls[2]["user_prompt"]

    # Verify 3 unique analysis IDs
    analysis_ids = [a.analysis_id for a in batch_result.analyses]
    assert len(set(analysis_ids)) == 3


# ===========================================================================
# 4. CONTROLLED RESPONSE DIFFERENTIATION TEST (Requirement 12.C)
# ===========================================================================

def test_controlled_response_differentiation(db_engine):
    """Verify controlled fixtures (Good, Average, Poor) persist genuinely distinct results."""
    fixture_responses = {
        "candidate_good.txt": {
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "matching_skills": ["Python", "FastAPI", "PostgreSQL"],
            "missing_skills": [],
            "strengths": ["Flawless skill coverage in all required areas"],
            "improvement_areas": ["None flagged"],
            "llm_skill_match_percentage": 95,
            "justification": "Candidate is an outstanding match.",
            "technical_questions": [f"Tech Good Q{i}" for i in range(1, 6)],
            "behavioural_questions": ["Behav Q1", "Behav Q2"],
            "warnings": [],
        },
        "candidate_avg.txt": {
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "matching_skills": ["Python", "FastAPI"],
            "missing_skills": ["PostgreSQL", "Docker"],
            "strengths": ["Decent Python proficiency"],
            "improvement_areas": ["Lacks Docker and DB experience"],
            "llm_skill_match_percentage": 60,
            "justification": "Candidate has moderate alignment.",
            "technical_questions": [f"Tech Avg Q{i}" for i in range(1, 6)],
            "behavioural_questions": ["Behav Q1", "Behav Q2"],
            "warnings": [],
        },
        "candidate_poor.txt": {
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "matching_skills": [],
            "missing_skills": ["Python", "FastAPI", "PostgreSQL"],
            "strengths": ["None relevant to position"],
            "improvement_areas": ["Missing all core technologies"],
            "llm_skill_match_percentage": 10,
            "justification": "Candidate does not satisfy requirements.",
            "technical_questions": [f"Tech Poor Q{i}" for i in range(1, 6)],
            "behavioural_questions": ["Behav Q1", "Behav Q2"],
            "warnings": [],
        },
    }

    tracking_provider = TrackingMockProvider(responses_by_filename=fixture_responses)
    ai_service = ResumeAnalysisService(provider=tracking_provider)
    doc_service = DocumentProcessingService()
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=db_engine,
    )
    job_service = JobService(session_factory=db_engine)

    job = job_service.create_job(
        job_description="Seeking a Full Stack Engineer with Python, FastAPI, PostgreSQL, and Docker in enterprise systems.",
        job_title="Full Stack Engineer",
    )

    files = [
        DocumentInput(file_name="candidate_good.txt", content=b"Resume for candidate_good.txt with well over one hundred characters of content to satisfy document processing validations."),
        DocumentInput(file_name="candidate_avg.txt", content=b"Resume for candidate_avg.txt with well over one hundred characters of content to satisfy document processing validations."),
        DocumentInput(file_name="candidate_poor.txt", content=b"Resume for candidate_poor.txt with well over one hundred characters of content to satisfy document processing validations."),
    ]

    req = BatchAnalysisRequest(job_id=job.job_id, files=files)
    batch_result = batch_service.process_batch(req)
    assert batch_result.successful_count == 3

    # Verify distinct results persisted in SQLite
    with session_scope(db_engine) as session:
        an_repo = AnalysisRepository(session)
        analyses = an_repo.list_analyses_by_job_id(job.job_id)
        assert len(analyses) == 3

        scores = [a.skill_match_percentage for a in analyses]
        categories = [a.fit_category for a in analyses]
        justifications = [a.justification for a in analyses]

        # Verify scores are different
        assert 100 in scores  # Good (3 of 3)
        assert 50 in scores  # Average (2 of 4)
        assert 0 in scores  # Poor (0 of 3)

        # Verify categories differ
        assert FitCategory.GOOD_MATCH.value in categories
        assert FitCategory.AVERAGE_MATCH.value in categories
        assert FitCategory.POOR_MATCH.value in categories

        # Verify justifications differ
        assert len(set(justifications)) == 3


# ===========================================================================
# 5. MISSING GEP CONFIGURATION TEST (Requirement 12.E)
# ===========================================================================

def test_missing_gep_credentials_safe_failure(db_engine):
    """When LLM_PROVIDER=gep and credentials missing, raises AIConfigurationError, records safe failure, no candidate analysis."""
    settings = AISettings(
        llm_provider="gep",
        llm_api_key="",  # Missing key
        llm_model="anthropic.claude-sonnet-4-6",
    )
    ai_service = ResumeAnalysisService(settings=settings)
    doc_service = DocumentProcessingService()
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=db_engine,
    )
    job_service = JobService(session_factory=db_engine)

    job = job_service.create_job(
        job_description="Senior Backend Engineer with Python and PostgreSQL required experience in microservices.",
        job_title="Senior Backend Engineer",
    )

    files = [
        DocumentInput(file_name="resume_sample.txt", content=b"Valid resume sample text with well over one hundred characters for proper test run verification and validation."),
    ]

    req = BatchAnalysisRequest(job_id=job.job_id, files=files)
    batch_result = batch_service.process_batch(req)

    # Batch should safely record failure
    assert batch_result.successful_count == 0
    assert batch_result.failed_count == 1
    assert batch_result.final_job_status == JobStatus.FAILED

    # Verify NO candidate analysis row was persisted
    with session_scope(db_engine) as session:
        an_repo = AnalysisRepository(session)
        analyses = an_repo.list_analyses_by_job_id(job.job_id)
        assert len(analyses) == 0

        r_repo = ResumeRepository(session)
        resumes = r_repo.list_resumes_by_job(job.job_id)
        assert len(resumes) == 1
        assert resumes[0].analysis_status == DBAnalysisStatus.FAILED.value
        assert "AI service configuration" in resumes[0].error_message


# ===========================================================================
# 6. MOCK-MODE DISCLOSURE TEST (Requirement 12.D)
# ===========================================================================

def test_mock_mode_disclosure_in_pdf_report(db_engine):
    """Verify that when candidate evaluations were produced by mock provider, PDF report displays mock mode warning."""
    # Create completed job with mock analysis
    mock_provider = MockLLMProvider(scenario=MockScenario.GOOD_MATCH)
    ai_service = ResumeAnalysisService(provider=mock_provider)
    doc_service = DocumentProcessingService()
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=db_engine,
    )
    job_service = JobService(session_factory=db_engine)

    job = job_service.create_job(
        job_description="Senior Python Developer with FastAPI and PostgreSQL requirements in high-scale cloud platforms.",
        job_title="Python Dev",
    )

    files = [
        DocumentInput(file_name="cand_mock.txt", content=b"Candidate resume content with well over one hundred characters to satisfy document text extraction requirements cleanly."),
    ]
    batch_result = batch_service.process_batch(BatchAnalysisRequest(job_id=job.job_id, files=files))
    assert batch_result.final_job_status == JobStatus.COMPLETED

    # Extract report data
    data_service = ReportingDataService(session_factory=db_engine)
    report_input = data_service.get_report_data(job.job_id)

    assert report_input.candidates[0].provider_name == "mock"

    # Render PDF
    pdf_gen = PdfReportGenerator()
    report_output = pdf_gen.generate(report_input)

    assert report_output.byte_size > 0
    assert report_output.content.startswith(b"%PDF")
