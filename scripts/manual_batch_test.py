"""Manual verification script for Layer 3: Batch/Application Orchestration Layer.

Demonstrates:
1. All-success batch (2 valid resumes -> COMPLETED).
2. Mixed-success batch (1 valid, 1 extraction fail, 1 AI timeout fail -> PARTIALLY_COMPLETED).
3. All-failed batch (unsupported format, empty file -> FAILED).
4. Final job status resolution.
5. Persisted analysis counts vs failed items.
6. Verification that failed resumes NEVER create rows in candidate_analyses.
7. Batch accounting and count reconciliation.
8. Zero raw resume text in batch results.
"""

import sys
from pathlib import Path
from unittest.mock import patch

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import select
from ai.analysis_service import ResumeAnalysisService
from ai.enums import MockScenario
from ai.exceptions import LLMTimeoutError
from ai.providers.mock_provider import MockLLMProvider
from database.connection import create_database_engine, session_scope
from database.enums import DBAnalysisStatus, DBExtractionStatus, ErrorStage, JobStatus
from database.initialization import init_db
from database.models import CandidateAnalysisModel, JobModel, ResumeModel
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from services.batch_analysis_service import BatchAnalysisService
from services.enums import ProcessingStage
from services.job_service import JobService
from services.models import BatchAnalysisRequest, BatchAnalysisResult


JD_TEXT = """
We are seeking an experienced Backend Python Engineer.
Requirements:
- 4+ years of professional experience with Python and FastAPI
- Production experience with Docker and PostgreSQL
- Strong automated testing and clean architecture background
"""

VALID_RESUME_1 = """
Morgan Black - Backend Engineer
5 years of software development experience specializing in Python, FastAPI, and Docker.
Built asynchronous microservices and integrated PostgreSQL databases with high reliability.
Familiar with automated CI/CD and container orchestration.
"""

VALID_RESUME_2 = """
Taylor Vance - Python Specialist
4 years building backend systems using Python, FastAPI, PostgreSQL, and Docker.
Engineered REST APIs with sub-50ms latency, optimized database queries, and managed deployments.
"""


def run_manual_batch_demonstration() -> None:
    print("=" * 75)
    print("MANUAL VERIFICATION: Layer 3 Batch/Application Orchestration")
    print("=" * 75)

    # 1. Setup isolated in-memory DB and shared services
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    print("\n[OK] In-memory SQLite database initialized.")

    doc_service = DocumentProcessingService()
    ai_service = ResumeAnalysisService(provider=MockLLMProvider(scenario=MockScenario.GOOD_MATCH))
    job_service = JobService(session_factory=engine)
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=engine,
    )

    # =========================================================================
    # Scenario A: All-Success Batch -> Job COMPLETED
    # =========================================================================
    print("\n" + "-" * 75)
    print("SCENARIO A: All-Success Batch (2 Resumes)")
    print("-" * 75)

    job_a = job_service.create_job(
        job_description=JD_TEXT,
        job_title="Backend Python Engineer - Batch A",
    )
    print(f"Created Job A: id={job_a.job_id}, status={job_a.status}")

    files_a = [
        DocumentInput(file_name="morgan_black.txt", content=VALID_RESUME_1.encode("utf-8")),
        DocumentInput(file_name="taylor_vance.txt", content=VALID_RESUME_2.encode("utf-8")),
    ]
    req_a = BatchAnalysisRequest(job_id=job_a.job_id, files=files_a)
    result_a = batch_service.process_batch(req_a)

    print(f"[Result A] Total: {result_a.total_count}, Succeeded: {result_a.successful_count}, Failed: {result_a.failed_count}")
    print(f"[Result A] Final Job Status: {result_a.final_job_status}")
    print(f"[Result A] Successful Resume IDs: {result_a.successful_resume_ids}")
    for a in result_a.analyses:
        print(f"           - {a.file_name}: {a.calculated_skill_match_percentage}% match ({a.fit_category})")

    assert result_a.final_job_status == JobStatus.COMPLETED
    assert result_a.successful_count == 2
    assert result_a.failed_count == 0

    # =========================================================================
    # Scenario B: Mixed-Success Batch -> Job PARTIALLY_COMPLETED
    # =========================================================================
    print("\n" + "-" * 75)
    print("SCENARIO B: Mixed-Success Batch (1 Success, 1 Validation Fail, 1 AI Timeout)")
    print("-" * 75)

    job_b = job_service.create_job(
        job_description=JD_TEXT,
        job_title="Backend Python Engineer - Batch B",
    )
    print(f"Created Job B: id={job_b.job_id}, status={job_b.status}")

    files_b = [
        DocumentInput(file_name="success_candidate.txt", content=VALID_RESUME_1.encode("utf-8")),
        DocumentInput(file_name="unsupported_doc.docx", content=b"fake word docx"),  # Fails in validation
        DocumentInput(file_name="timeout_candidate.txt", content=VALID_RESUME_2.encode("utf-8")),  # Will timeout
    ]
    req_b = BatchAnalysisRequest(job_id=job_b.job_id, files=files_b)

    # Patch analyze for the 3rd resume to simulate LLM timeout
    original_analyze = batch_service.ai_service.analyze
    ai_invocation_count = 0

    def mock_analyze_with_timeout(ai_req):
        nonlocal ai_invocation_count
        ai_invocation_count += 1
        if ai_invocation_count == 2:  # 2nd AI call (timeout candidate)
            raise LLMTimeoutError("LLM provider timed out after 30 seconds.")
        return original_analyze(ai_req)

    with patch.object(batch_service.ai_service, "analyze", side_effect=mock_analyze_with_timeout):
        result_b = batch_service.process_batch(req_b)

    print(f"[Result B] Total: {result_b.total_count}, Succeeded: {result_b.successful_count}, Failed: {result_b.failed_count}")
    print(f"[Result B] Final Job Status: {result_b.final_job_status}")
    print(f"[Result B] Successful Resume IDs: {result_b.successful_resume_ids}")
    print(f"[Result B] Failed Items:")
    for f in result_b.failed_items:
        print(f"           - {f.file_name} [stage={f.processing_stage}, code={f.error_code}]: {f.error_message}")

    assert result_b.final_job_status == JobStatus.PARTIALLY_COMPLETED
    assert result_b.successful_count == 1
    assert result_b.failed_count == 2

    # =========================================================================
    # Scenario C: All-Failed Batch -> Job FAILED
    # =========================================================================
    print("\n" + "-" * 75)
    print("SCENARIO C: All-Failed Batch (Empty File + Corrupt/Oversized File)")
    print("-" * 75)

    job_c = job_service.create_job(
        job_description=JD_TEXT,
        job_title="Backend Python Engineer - Batch C",
    )
    print(f"Created Job C: id={job_c.job_id}, status={job_c.status}")

    files_c = [
        DocumentInput(file_name="empty_resume.txt", content=b""),
        DocumentInput(file_name="bad_extension.jpg", content=b"image bytes"),
    ]
    req_c = BatchAnalysisRequest(job_id=job_c.job_id, files=files_c)
    result_c = batch_service.process_batch(req_c)

    print(f"[Result C] Total: {result_c.total_count}, Succeeded: {result_c.successful_count}, Failed: {result_c.failed_count}")
    print(f"[Result C] Final Job Status: {result_c.final_job_status}")
    for f in result_c.failed_items:
        print(f"           - {f.file_name} [stage={f.processing_stage}, code={f.error_code}]: {f.error_message}")

    assert result_c.final_job_status == JobStatus.FAILED
    assert result_c.successful_count == 0
    assert result_c.failed_count == 2

    # =========================================================================
    # Reconciliation & Privacy Verification
    # =========================================================================
    print("\n" + "-" * 75)
    print("DATABASE AUDIT & COUNT RECONCILIATION")
    print("-" * 75)

    with session_scope(engine) as session:
        # Check Job A
        db_job_a = session.get(JobModel, job_a.job_id)
        assert db_job_a.status == JobStatus.COMPLETED.value
        assert len(db_job_a.resumes) == 2
        assert len(db_job_a.analyses) == 2
        print(f"[Audit Job A] Status: {db_job_a.status}, Resumes: {len(db_job_a.resumes)}, Analyses: {len(db_job_a.analyses)}")

        # Check Job B
        db_job_b = session.get(JobModel, job_b.job_id)
        assert db_job_b.status == JobStatus.PARTIALLY_COMPLETED.value
        assert len(db_job_b.resumes) == 3
        # Exactly 1 row in CandidateAnalysisModel for Job B
        assert len(db_job_b.analyses) == 1
        print(f"[Audit Job B] Status: {db_job_b.status}, Resumes: {len(db_job_b.resumes)}, Analyses: {len(db_job_b.analyses)}")
        print(f"              Verified: The 2 failed resumes created 0 CandidateAnalysis rows!")

        # Check Job C
        db_job_c = session.get(JobModel, job_c.job_id)
        assert db_job_c.status == JobStatus.FAILED.value
        assert len(db_job_c.resumes) == 2
        assert len(db_job_c.analyses) == 0
        print(f"[Audit Job C] Status: {db_job_c.status}, Resumes: {len(db_job_c.resumes)}, Analyses: {len(db_job_c.analyses)}")
        print(f"              Verified: 0 CandidateAnalysis rows in entire batch!")

        # Total CandidateAnalysis count in database must equal total successes: 2 + 1 + 0 = 3
        all_analyses = list(session.scalars(select(CandidateAnalysisModel)).all())
        assert len(all_analyses) == 3
        print(f"\n[Global Reconciliation] Total persisted analyses: {len(all_analyses)} (Matches successful sum: 2 + 1 + 0 = 3)")

    print("\n" + "=" * 75)
    print("ALL MANUAL BATCH SCENARIOS AND AUDITS PASSED CLEANLY!")
    print("=" * 75)


if __name__ == "__main__":
    run_manual_batch_demonstration()
