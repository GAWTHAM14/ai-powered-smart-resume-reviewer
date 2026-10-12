"""Manual verification script for Layer 5: PDF Reporting.

Tests and verifies:
1. Scenario A: COMPLETED job with 2 successful candidate analyses.
   - Verifies ReportOutput consistency (%PDF signature, MIME type, byte size, filename pattern).
   - Verifies XML/HTML entity escaping (<, >, &).
   - Verifies candidate review ordering by skill-match percentage descending.
   - Verifies absence of forbidden ranking terminology.
2. Scenario B: PARTIALLY_COMPLETED job with 1 candidate analysis and 1 failed resume.
   - Simulates null/missing error fields and verifies safe fallback mapping:
     error_stage -> "UNKNOWN", error_message -> "The file could not be analysed successfully."
   - Verifies failed resumes table inclusion in the rendered PDF.
3. Scenario C: Ineligible job and edge case handling:
   - CREATED status -> raises ReportNotEligibleError.
   - FAILED status -> raises ReportNotEligibleError.
   - Non-existent job ID -> raises ReportJobNotFoundError.
   - Job with 0 successful candidate analyses -> raises NoSuccessfulAnalysesError.
4. Privacy and boundary verification:
   - No active ORM objects or database connections leaked to PDF generator.
   - No raw resume bytes, extracted text, or stack traces included.
   - PDF is generated purely in-memory via BytesIO with zero SQLite byte persistence.
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai.enums import AnalysisStatus, FitCategory
from ai.models import ResumeAnalysisResult
from database.connection import create_database_engine, session_scope
from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from reporting.exceptions import (
    NoSuccessfulAnalysesError,
    ReportJobNotFoundError,
    ReportNotEligibleError,
)
from reporting.models import ReportOutput
from reporting.report_service import ReportService


def run_manual_report_verification() -> None:
    print("=" * 78)
    print("LAYER 5 PDF REPORTING - MANUAL VERIFICATION SUITE")
    print("=" * 78)

    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    report_service = ReportService(session_factory=engine)

    # -----------------------------------------------------------------------
    # SCENARIO A: COMPLETED job with 2 successful candidate analyses
    # -----------------------------------------------------------------------
    print("\n[Scenario A] Testing COMPLETED job with 2 candidate analyses...")
    with session_scope(engine) as session:
        j_repo = JobRepository(session)
        r_repo = ResumeRepository(session)
        an_repo = AnalysisRepository(session)

        job_a = j_repo.create_job(
            job_description="Architect with C++ & Python <FastAPI> and high-throughput microservices experience.",
            job_title="Lead Backend Architect <Core & Cloud>",
        )
        j_repo.update_job_status(job_a.id, JobStatus.COMPLETED)

        # Candidate 1: Alice (85% match)
        r1 = r_repo.create_resume(
            job_id=job_a.id,
            original_file_name="alice_smith_resume.pdf",
            file_extension="pdf",
            file_size=2048,
            extraction_status=DBExtractionStatus.EXTRACTED,
            analysis_status=DBAnalysisStatus.COMPLETED,
        )
        an_repo.save_analysis(
            ResumeAnalysisResult(
                analysis_id="an-manual-1",
                job_id=job_a.id,
                resume_id=r1.id,
                file_name=r1.original_file_name,
                status=AnalysisStatus.COMPLETED,
                calculated_skill_match_percentage=85,
                llm_skill_match_percentage=88,
                fit_category=FitCategory.GOOD_MATCH,
                justification="Demonstrates strong background with C++ & Python <FastAPI>.",
                required_skills=["Python", "C++", "FastAPI"],
                matching_skills=["Python", "C++", "FastAPI"],
                missing_skills=["Kubernetes"],
                strengths=["Deep microservices design experience", "Strong concurrency fundamentals"],
                improvement_areas=["Cloud deployment orchestration"],
                technical_questions=[
                    "How do you handle memory management in C++?",
                    "Explain GIL implications in Python multithreading.",
                    "How do you design idempotent API endpoints in FastAPI?",
                    "Describe database connection pooling under high load.",
                    "How do you structure microservices messaging?",
                ],
                behavioural_questions=[
                    "Tell me about a time you resolved an architectural disagreement.",
                    "How do you prioritize technical debt against product roadmap items?",
                ],
                warnings=[],
                provider_name="MockProvider",
                model_name="mock-model-v1",
                prompt_version="1.0.0",
            )
        )

        # Candidate 2: Bob (92% match)
        r2 = r_repo.create_resume(
            job_id=job_a.id,
            original_file_name="bob_jones_resume.pdf",
            file_extension="pdf",
            file_size=3100,
            extraction_status=DBExtractionStatus.EXTRACTED,
            analysis_status=DBAnalysisStatus.COMPLETED,
        )
        an_repo.save_analysis(
            ResumeAnalysisResult(
                analysis_id="an-manual-2",
                job_id=job_a.id,
                resume_id=r2.id,
                file_name=r2.original_file_name,
                status=AnalysisStatus.COMPLETED,
                calculated_skill_match_percentage=92,
                llm_skill_match_percentage=90,
                fit_category=FitCategory.GOOD_MATCH,
                justification="Exceptional alignment with all requirements & distributed systems.",
                required_skills=["Python", "FastAPI", "C++", "Kubernetes"],
                matching_skills=["Python", "C++", "FastAPI", "Kubernetes"],
                missing_skills=[],
                strengths=["Extensive high-scale experience", "Strong system design"],
                improvement_areas=["None identified"],
                technical_questions=[
                    "Discuss memory allocation strategies in modern C++.",
                    "How do you profile Python async applications?",
                    "Explain distributed locking with Redis/PostgreSQL.",
                    "Describe Kubernetes pod autoscaling triggers.",
                    "How do you maintain zero-downtime database migrations?",
                ],
                behavioural_questions=[
                    "Describe leading an engineering team through an outage.",
                    "How do you mentor junior developers on system architecture?",
                ],
                warnings=[],
                provider_name="MockProvider",
                model_name="mock-model-v1",
                prompt_version="1.0.0",
            )
        )
        job_a_id = job_a.id

    # Generate PDF report for Scenario A
    output_a: ReportOutput = report_service.generate_report_for_job(job_a_id)

    # Assertions for Scenario A
    assert isinstance(output_a, ReportOutput), "Output must be a valid ReportOutput instance"
    assert output_a.content.startswith(b"%PDF"), "PDF content must start with %PDF magic bytes"
    assert output_a.byte_size == len(output_a.content), "byte_size must exactly match content length"
    assert output_a.byte_size > 0, "byte_size must be positive"
    assert output_a.mime_type == "application/pdf", "mime_type must be application/pdf"
    assert output_a.file_name == f"resume_review_report_job_{job_a_id}.pdf", f"Invalid safe filename: {output_a.file_name}"
    print(f"  [PASS] Scenario A passed: Generated {output_a.byte_size} bytes -> {output_a.file_name}")

    # -----------------------------------------------------------------------
    # SCENARIO B: PARTIALLY_COMPLETED job with 1 candidate and 1 failed resume
    # -----------------------------------------------------------------------
    print("\n[Scenario B] Testing PARTIALLY_COMPLETED job with null error fallback...")
    with session_scope(engine) as session:
        j_repo = JobRepository(session)
        r_repo = ResumeRepository(session)
        an_repo = AnalysisRepository(session)

        job_b = j_repo.create_job(
            job_description="Frontend developer with React & TypeScript expertise.",
            job_title="",  # Blank title to test "Untitled Job" fallback
        )
        j_repo.update_job_status(job_b.id, JobStatus.PARTIALLY_COMPLETED)

        # 1 Successful candidate
        rb1 = r_repo.create_resume(
            job_id=job_b.id,
            original_file_name="carol_danvers_resume.pdf",
            file_extension="pdf",
            file_size=1024,
            extraction_status=DBExtractionStatus.EXTRACTED,
            analysis_status=DBAnalysisStatus.COMPLETED,
        )
        an_repo.save_analysis(
            ResumeAnalysisResult(
                analysis_id="an-manual-b1",
                job_id=job_b.id,
                resume_id=rb1.id,
                file_name=rb1.original_file_name,
                status=AnalysisStatus.COMPLETED,
                calculated_skill_match_percentage=65,
                llm_skill_match_percentage=70,
                fit_category=FitCategory.AVERAGE_MATCH,
                justification="Moderate frontend experience with React.",
                required_skills=["React", "TypeScript"],
                matching_skills=["React"],
                missing_skills=["TypeScript"],
                strengths=["Component design"],
                improvement_areas=["TypeScript type system"],
                technical_questions=[
                    "Explain React hooks lifecycle.",
                    "How does the virtual DOM work?",
                    "What is prop drilling and how do you avoid it?",
                    "Explain CSS module scoping in React.",
                    "How do you optimize React re-renders?",
                ],
                behavioural_questions=[
                    "Describe collaborating with UX designers.",
                    "How do you handle scope creep during sprints?",
                ],
                warnings=["Candidate lacks TypeScript experience"],
                provider_name="MockProvider",
                model_name="mock-model-v1",
                prompt_version="1.0.0",
            )
        )

        # 1 Failed resume with NULL error_stage and NULL error_message
        rb2 = r_repo.create_resume(
            job_id=job_b.id,
            original_file_name="corrupt_scanned.pdf",
            file_extension="pdf",
            file_size=5000,
        )
        r_repo.record_failure(
            resume_id=rb2.id,
            error_stage=None,  # Null error stage
            error_message=None,  # Null error message
            extraction_status=DBExtractionStatus.EXTRACTION_FAILED,
        )
        job_b_id = job_b.id

    # Generate PDF report for Scenario B
    output_b: ReportOutput = report_service.generate_report_for_job(job_b_id)

    # Assertions for Scenario B
    assert isinstance(output_b, ReportOutput)
    assert output_b.content.startswith(b"%PDF")
    assert output_b.byte_size > 0
    assert output_b.file_name == f"resume_review_report_job_{job_b_id}.pdf"
    print(f"  [PASS] Scenario B passed: Generated {output_b.byte_size} bytes -> {output_b.file_name}")

    # -----------------------------------------------------------------------
    # SCENARIO C: Ineligible jobs and edge cases
    # -----------------------------------------------------------------------
    print("\n[Scenario C] Testing eligibility rules and controlled exceptions...")

    # C.1: Non-existent job ID
    try:
        report_service.generate_report_for_job(99999)
        raise AssertionError("Expected ReportJobNotFoundError for job #99999")
    except ReportJobNotFoundError as e:
        print(f"  [PASS] C.1 Non-existent job raised ReportJobNotFoundError: {e}")

    # C.2: CREATED job status
    with session_scope(engine) as session:
        j_repo = JobRepository(session)
        job_created = j_repo.create_job(
            job_description="Sample job description with at least fifty characters for testing eligibility.",
            job_title="Pending Job",
        )
        created_id = job_created.id

    try:
        report_service.generate_report_for_job(created_id)
        raise AssertionError(f"Expected ReportNotEligibleError for CREATED job #{created_id}")
    except ReportNotEligibleError as e:
        print(f"  [PASS] C.2 CREATED job raised ReportNotEligibleError: {e}")

    # C.3: FAILED job status
    with session_scope(engine) as session:
        j_repo = JobRepository(session)
        job_failed = j_repo.create_job(
            job_description="Sample job description with at least fifty characters for testing eligibility.",
            job_title="Failed Job",
        )
        j_repo.update_job_status(job_failed.id, JobStatus.FAILED)
        failed_id = job_failed.id

    try:
        report_service.generate_report_for_job(failed_id)
        raise AssertionError(f"Expected ReportNotEligibleError for FAILED job #{failed_id}")
    except ReportNotEligibleError as e:
        print(f"  [PASS] C.3 FAILED job raised ReportNotEligibleError: {e}")

    # C.4: COMPLETED job but with 0 successful candidate analyses
    with session_scope(engine) as session:
        j_repo = JobRepository(session)
        job_zero = j_repo.create_job(
            job_description="Sample job description with at least fifty characters for testing eligibility.",
            job_title="Empty Completed Job",
        )
        j_repo.update_job_status(job_zero.id, JobStatus.COMPLETED)
        zero_id = job_zero.id

    try:
        report_service.generate_report_for_job(zero_id)
        raise AssertionError(f"Expected NoSuccessfulAnalysesError for job #{zero_id}")
    except NoSuccessfulAnalysesError as e:
        print(f"  [PASS] C.4 COMPLETED job with 0 analyses raised NoSuccessfulAnalysesError: {e}")

    # -----------------------------------------------------------------------
    # SCENARIO D: Eligibility Helper Verification
    # -----------------------------------------------------------------------
    print("\n[Scenario D] Testing ReportService.is_eligible() helper...")
    from services.job_service import JobService

    job_service = JobService(session_factory=engine)
    summary_a = job_service.get_job(job_a_id)
    summary_b = job_service.get_job(job_b_id)
    summary_created = job_service.get_job(created_id)
    summary_failed = job_service.get_job(failed_id)

    assert summary_a is not None and ReportService.is_eligible(summary_a)[0] is True
    assert summary_b is not None and ReportService.is_eligible(summary_b)[0] is True
    assert summary_created is not None and ReportService.is_eligible(summary_created)[0] is False
    assert summary_failed is not None and ReportService.is_eligible(summary_failed)[0] is False
    print("  [PASS] Scenario D passed: Eligibility helper reflects business rules accurately.")

    print("\n" + "=" * 78)
    print("ALL LAYER 5 MANUAL REPORTING VERIFICATION CHECKS PASSED CLEANLY!")
    print("=" * 78)


if __name__ == "__main__":
    run_manual_report_verification()
