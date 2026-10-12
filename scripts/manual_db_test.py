"""Manual verification script for Layer 2: SQLite Persistence Layer.

Demonstrates:
1. Database schema initialization with SQLite foreign key enforcement.
2. Job creation and lifecycle status management.
3. Resume creation with NOT_STARTED defaults (privacy-preserving: no raw bytes/text).
4. Successful CandidateAnalysisModel persistence for completed AI analysis.
5. AI failure recording on ResumeModel without creating invalid candidate_analyses rows.
6. Boundary validation (numeric string parsing & non-numeric rejection).
7. Cascade deletion verification.
"""

import sys
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.connection import create_database_engine, session_scope
from database.initialization import init_db
from database.enums import JobStatus, DBExtractionStatus, DBAnalysisStatus, ErrorStage
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from database.repositories.analysis_repository import AnalysisRepository
from ai.models import ResumeAnalysisResult
from ai.enums import FitCategory, AnalysisStatus


def run_manual_db_verification() -> None:
    print("=" * 70)
    print("MANUAL VERIFICATION: SQLite Persistence Layer (Layer 2)")
    print("=" * 70)

    # 1. Initialize Engine & Schema
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    print("\n[OK] In-memory SQLite database initialized with Foreign Key enforcement.")

    with session_scope(engine) as session:
        job_repo = JobRepository(session)
        resume_repo = ResumeRepository(session)
        analysis_repo = AnalysisRepository(session)

        # 2. Create Job
        job = job_repo.create_job(
            job_title="Senior Python Backend Engineer",
            job_description="Seeking a Senior Python Backend Engineer with 5+ years experience in FastAPI, PostgreSQL, and Docker.",
        )
        session.flush()
        print(f"\n[OK] Created Job (id={job.id}, title='{job.job_title}', status='{job.status}')")

        # 3. Create Resumes with NOT_STARTED defaults
        r1 = resume_repo.create_resume(
            job_id=job.id,
            original_file_name="alex_rivera_resume.pdf",
            file_extension="pdf",
            file_size=102400,
        )
        r2 = resume_repo.create_resume(
            job_id=job.id,
            original_file_name="jordan_lee_resume.txt",
            file_extension="txt",
            file_size=4096,
        )
        session.flush()
        print(f"[OK] Created Resume 1: id={r1.id}, file='{r1.original_file_name}', ext_status='{r1.extraction_status}', an_status='{r1.analysis_status}'")
        print(f"[OK] Created Resume 2: id={r2.id}, file='{r2.original_file_name}', ext_status='{r2.extraction_status}', an_status='{r2.analysis_status}'")

        # 4. Simulate Document Extraction
        resume_repo.update_extraction_status(r1.id, DBExtractionStatus.EXTRACTED)
        resume_repo.update_extraction_status(r2.id, DBExtractionStatus.EXTRACTED)
        session.flush()
        print(f"[OK] Updated extraction status for both resumes to '{DBExtractionStatus.EXTRACTED.value}'.")

        # 5. Simulate Successful AI Analysis for Resume 1
        success_result = ResumeAnalysisResult(
            analysis_id="an-manual-test-001",
            job_id=str(job.id),  # Numeric string to test boundary conversion
            resume_id=r1.id,      # Direct integer
            file_name="alex_rivera_resume.pdf",
            status=AnalysisStatus.COMPLETED,
            calculated_skill_match_percentage=85,
            llm_skill_match_percentage=85,
            fit_category=FitCategory.GOOD_MATCH,
            justification="Strong experience in Python, FastAPI, and Docker with relevant production history.",
            required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
            matching_skills=["Python", "FastAPI", "Docker"],
            missing_skills=["PostgreSQL"],
            strengths=["Extensive backend architecture experience", "Production containerization"],
            improvement_areas=["Limited PostgreSQL specifics"],
            technical_questions=["Explain how you optimize async DB queries in FastAPI."],
            behavioural_questions=["Describe a complex production incident you resolved."],
            warnings=[],
            provider_name="gemini",
            model_name="gemini-2.5-pro",
            prompt_version="1.0.0",
        )
        saved_analysis = analysis_repo.save_analysis(success_result)
        resume_repo.update_analysis_status(r1.id, DBAnalysisStatus.COMPLETED)
        session.flush()
        print(f"[OK] Saved CandidateAnalysis for Resume 1 (analysis_id={saved_analysis.analysis_id}, match={saved_analysis.skill_match_percentage}%, fit='{saved_analysis.fit_category}')")

        # 6. Simulate AI Failure for Resume 2 (Record on ResumeModel, no candidate_analyses row)
        resume_repo.record_failure(
            resume_id=r2.id,
            error_stage=ErrorStage.AI_ANALYSIS,
            error_message="Provider timeout: AI service failed to respond within 30 seconds.",
        )
        session.flush()
        print(f"[OK] Recorded AI failure on Resume 2: an_status='{r2.analysis_status}', stage='{r2.error_stage}', error='{r2.error_message}'")

        # Verify candidate_analyses count for Resume 2
        r2_analysis = analysis_repo.get_analysis_by_resume_id(r2.id)
        assert r2_analysis is None, "Failed AI operation must NOT create candidate_analyses row!"
        print(f"[OK] Verified: No candidate_analyses row created for failed Resume 2.")

        # 7. Update Job Status to PARTIALLY_COMPLETED
        job_repo.update_job_status(job.id, JobStatus.PARTIALLY_COMPLETED)
        session.flush()
        print(f"[OK] Job status transitioned to '{job.status}'.")

        # 8. Boundary Validation Check
        try:
            analysis_repo.parse_numeric_id("invalid-uuid-abc", "job_id")
            raise AssertionError("Should have rejected non-numeric ID")
        except ValueError as e:
            print(f"[OK] Boundary validation correctly rejected non-numeric ID: {e}")

        # 9. Test Presentation Dict Formatting
        pres_dict = analysis_repo.to_presentation_dict(saved_analysis)
        print(f"\n[OK] Presentation Dictionary sample:\n     File: {pres_dict['file_name']}, Fit: {pres_dict['fit_category']}, Skills: {pres_dict['matching_skills']}")

        # 10. Test Cascade Deletion
        job_id = job.id
        job_repo.delete_job(job_id)
        session.flush()
        session.expunge_all()

        assert job_repo.get_job_by_id(job_id) is None
        assert resume_repo.get_resume_by_id(r1.id) is None
        assert resume_repo.get_resume_by_id(r2.id) is None
        assert analysis_repo.get_analysis_by_id(saved_analysis.analysis_id) is None
        print(f"\n[OK] Cascade deletion verified: Deleting Job {job_id} cleanly removed resumes and analyses.")

    print("\n" + "=" * 70)
    print("ALL MANUAL VERIFICATIONS PASSED CLEANLY!")
    print("=" * 70)


if __name__ == "__main__":
    run_manual_db_verification()
