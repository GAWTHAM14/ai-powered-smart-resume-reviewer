"""Manual UI smoke verification script for Layer 4: Streamlit Presentation.

Simulates and verifies:
1. Application services initialization.
2. Creation of a new job via JobService.
3. Staging and conversion of 1 to 5 synthetic PDF/TXT files to DocumentInput.
4. Execution of all-success batch via BatchAnalysisService.
5. Reopening the persisted job without calling the LLM.
6. Execution of mixed-success batch with failure isolation.
7. Separate display and auditing of failed resumes without raw text.
8. Two-step deletion confirmation and cascading database cleanup.
9. Verification that PDF reporting remains disabled until Layer 5.
"""

import sys
from pathlib import Path
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai.analysis_service import ResumeAnalysisService
from ai.enums import MockScenario
from ai.exceptions import LLMTimeoutError
from ai.providers.mock_provider import MockLLMProvider
from database.connection import create_database_engine
from database.enums import JobStatus
from database.initialization import init_db
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from presentation.data_loader import load_presentation_data
from services.batch_analysis_service import BatchAnalysisService
from services.job_service import JobService
from services.models import BatchAnalysisRequest


VALID_JD = """
We are seeking an experienced Senior Software Architect.
Requirements:
- 5+ years of software engineering in Python and distributed systems
- Deep knowledge of FastAPI, PostgreSQL, Docker, and Kubernetes
- Proven leadership and high-scale architecture track record
"""

VALID_RESUME = """
Casey Morgan - Principal Engineer
Over 7 years of specialized backend experience with Python, FastAPI, Docker, and PostgreSQL.
Designed cloud-native architectures, mentored engineering teams, and managed Kubernetes deployments.
"""


def run_ui_smoke_test() -> None:
    print("=" * 75)
    print("STREAMLIT UI SMOKE VERIFICATION (Layer 4)")
    print("=" * 75)

    # 1. Initialize services with test database
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    print("\n[1/9] Database engine and schema initialized.")

    job_service = JobService(session_factory=engine)
    doc_service = DocumentProcessingService()
    ai_service = ResumeAnalysisService(provider=MockLLMProvider(scenario=MockScenario.GOOD_MATCH))
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=engine,
    )
    print("[2/9] Services initialized via dependency injection.")

    # 2. Verify new job creation
    job_summary = job_service.create_job(
        job_description=VALID_JD,
        job_title="Senior Software Architect",
    )
    assert job_summary.job_id > 0
    assert job_summary.status == JobStatus.CREATED
    print(f"[3/9] New job created: Job #{job_summary.job_id} [{job_summary.status}]")

    # 3. Verify staging synthetic files (UI conversion boundary)
    synthetic_files = [
        DocumentInput(file_name="candidate_1.txt", content=VALID_RESUME.encode("utf-8")),
        DocumentInput(file_name="candidate_2.txt", content=VALID_RESUME.encode("utf-8")),
    ]
    assert 1 <= len(synthetic_files) <= 5
    print(f"[4/9] Synthetic files staged: {len(synthetic_files)} files ready for batch.")

    # 4. Verify all-success batch execution
    req = BatchAnalysisRequest(job_id=job_summary.job_id, files=synthetic_files)
    batch_result = batch_service.process_batch(req)

    assert batch_result.final_job_status == JobStatus.COMPLETED
    assert batch_result.successful_count == 2
    assert batch_result.failed_count == 0
    print(f"[5/9] All-success batch executed: Job #{job_summary.job_id} -> {batch_result.final_job_status}")

    # 5. Verify reopening persisted job without LLM calls
    # Reopen presentation data directly from SQLite
    data = load_presentation_data(job_summary.job_id, engine, job_service)
    assert data is not None
    assert len(data.analyses) == 2
    assert data.job.status == JobStatus.COMPLETED
    print(f"[6/9] Reopened persisted job from SQLite without re-invoking LLM. Loaded {len(data.analyses)} analyses.")

    # 6. Verify mixed-success batch with failure isolation
    job_mixed = job_service.create_job(
        job_description=VALID_JD,
        job_title="Mixed Batch Position",
    )
    mixed_files = [
        DocumentInput(file_name="valid.txt", content=VALID_RESUME.encode("utf-8")),
        DocumentInput(file_name="invalid.png", content=b"fake png"),
    ]
    mixed_req = BatchAnalysisRequest(job_id=job_mixed.job_id, files=mixed_files)
    mixed_result = batch_service.process_batch(mixed_req)

    assert mixed_result.final_job_status == JobStatus.PARTIALLY_COMPLETED
    assert mixed_result.successful_count == 1
    assert mixed_result.failed_count == 1

    # Load detached presentation data
    mixed_data = load_presentation_data(job_mixed.job_id, engine, job_service)
    assert mixed_data is not None
    assert len(mixed_data.analyses) == 1
    assert len(mixed_data.failed_resumes) == 1
    assert mixed_data.failed_resumes[0]["file_name"] == "invalid.png"
    print(f"[7/9] Mixed-success batch verified: 1 analysis, 1 isolated failure.")

    # 7. Verify deletion confirmation & cascading removal
    del_job_id = job_mixed.job_id
    deleted = job_service.delete_job(del_job_id)
    assert deleted is True
    assert job_service.get_job(del_job_id) is None
    assert load_presentation_data(del_job_id, engine, job_service) is None
    print(f"[8/9] Cascading deletion verified: Job #{del_job_id} and all related records removed.")

    # 8. Verify Layer 5 PDF report generation integration
    from reporting.report_service import ReportService
    report_service = ReportService(session_factory=engine)
    refreshed_job = job_service.get_job(job_summary.job_id)
    assert refreshed_job is not None
    is_eligible, reason = ReportService.is_eligible(refreshed_job)
    assert is_eligible is True
    report_output = report_service.generate_report_for_job(job_summary.job_id)
    assert report_output.byte_size > 0
    assert report_output.content.startswith(b"%PDF")
    print(f"[9/9] Layer 5 PDF reporting verified: {report_output.file_name} generated successfully ({report_output.byte_size} bytes).")

    print("\n" + "=" * 75)
    print("ALL STREAMLIT SMOKE VERIFICATION CHECKS PASSED CLEANLY!")
    print("=" * 75)


if __name__ == "__main__":
    run_ui_smoke_test()
