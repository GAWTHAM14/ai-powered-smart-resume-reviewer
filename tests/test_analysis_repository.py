"""Unit tests for AnalysisRepository, mapping boundary validation, and transactions."""

from datetime import datetime, timezone
import pytest

from ai.enums import AnalysisStatus, FitCategory
from ai.models import ResumeAnalysisResult
from database.connection import create_database_engine, create_session_factory, session_scope
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository, parse_numeric_id
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository


@pytest.fixture
def test_env():
    """Provide isolated in-memory SQLite database environment."""
    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)
    session_factory = create_session_factory(engine)
    return session_factory


def _make_dummy_result(
    analysis_id: str = "an-test-01",
    job_id: int | str = 1,
    resume_id: int | str = 1,
    status: AnalysisStatus = AnalysisStatus.COMPLETED,
    score: int = 80,
) -> ResumeAnalysisResult:
    return ResumeAnalysisResult(
        analysis_id=analysis_id,
        job_id=job_id,
        resume_id=resume_id,
        file_name="alex_rivera.pdf",
        status=status,
        required_skills=["Python", "FastAPI", "Docker"],
        matching_skills=["Python", "FastAPI"],
        missing_skills=["Docker"],
        strengths=["Strong Python backend experience"],
        improvement_areas=["Limited containerization evidence"],
        calculated_skill_match_percentage=score,
        llm_skill_match_percentage=score,
        fit_category=FitCategory.GOOD_MATCH if score >= 75 else FitCategory.AVERAGE_MATCH,
        justification="Candidate matches 2 out of 3 core requirements.",
        technical_questions=["TQ1", "TQ2", "TQ3", "TQ4", "TQ5"],
        behavioural_questions=["BQ1", "BQ2"],
        warnings=[],
        provider_name="mock",
        model_name="mock-model",
        prompt_version="resume-analysis-v1",
        completed_at=datetime.now(timezone.utc).isoformat(),
    )


def test_parse_numeric_id_validation():
    """Verify numeric ID validation at the persistence mapping boundary (Refinement 5)."""
    assert parse_numeric_id(10, "job_id") == 10
    assert parse_numeric_id("42", "job_id") == 42
    assert parse_numeric_id("  105  ", "job_id") == 105

    # Rejects non-numeric strings
    with pytest.raises(ValueError) as exc:
        parse_numeric_id("job-101", "job_id")
    assert "non-numeric value rejected" in str(exc.value)

    # Rejects zero or negative numbers
    with pytest.raises(ValueError):
        parse_numeric_id(0, "job_id")

    with pytest.raises(ValueError):
        parse_numeric_id("-5", "resume_id")


def test_save_successful_analysis(test_env):
    """Verify mapping ResumeAnalysisResult to CandidateAnalysisModel and saving cleanly."""
    with session_scope(test_env) as session:
        job = JobRepository(session).create_job("Job for analysis persistence.")
        resume = ResumeRepository(session).create_resume(job.id, "alex.pdf", ".pdf", 5000)
        session.flush()

        ai_result = _make_dummy_result(
            analysis_id="an-save-01",
            job_id=job.id,
            resume_id=resume.id,
            score=85,
        )

        analysis_repo = AnalysisRepository(session)
        record = analysis_repo.save_analysis(ai_result)

        assert record.id is not None
        assert record.analysis_id == "an-save-01"
        assert record.skill_match_percentage == 85
        assert record.fit_category == "Good Match"
        assert record.required_skills == ["Python", "FastAPI", "Docker"]
        assert len(record.technical_questions) == 5
        assert len(record.behavioural_questions) == 2

    # Verify retrieval in separate session
    with session_scope(test_env) as session:
        analysis_repo = AnalysisRepository(session)
        loaded = analysis_repo.get_analysis_by_id("an-save-01")
        assert loaded is not None
        assert loaded.analysis_id == "an-save-01"
        assert loaded.skill_match_percentage == 85


def test_save_analysis_with_numeric_string_ids(test_env):
    """Verify numeric strings (e.g. '1', '2') convert cleanly to foreign key integers."""
    with session_scope(test_env) as session:
        job = JobRepository(session).create_job("Job for string ID test.")
        resume = ResumeRepository(session).create_resume(job.id, "jordan.pdf", ".pdf", 8000)
        session.flush()

        # Pass IDs as strings
        ai_result = _make_dummy_result(
            analysis_id="an-str-id-01",
            job_id=str(job.id),
            resume_id=str(resume.id),
        )

        analysis_repo = AnalysisRepository(session)
        record = analysis_repo.save_analysis(ai_result)

        assert record.job_id == job.id
        assert record.resume_id == resume.id


def test_save_analysis_rejects_failed_status(test_env):
    """Verify candidate_analyses rows are not created for failed analyses (Refinement 4)."""
    with session_scope(test_env) as session:
        job = JobRepository(session).create_job("Job for failed analysis test.")
        resume = ResumeRepository(session).create_resume(job.id, "fail.pdf", ".pdf", 4000)
        session.flush()

        failed_result = _make_dummy_result(
            analysis_id="an-fail-01",
            job_id=job.id,
            resume_id=resume.id,
            status=AnalysisStatus.FAILED,
        )

        analysis_repo = AnalysisRepository(session)
        with pytest.raises(ValueError) as exc:
            analysis_repo.save_analysis(failed_result)
        assert "Cannot persist CandidateAnalysisModel for non-completed analysis" in str(exc.value)


def test_get_by_resume_id_and_list_by_job_id(test_env):
    """Verify querying analysis by resume_id and listing analyses by job_id."""
    with session_scope(test_env) as session:
        job = JobRepository(session).create_job("Job with multiple analyses.")
        r1 = ResumeRepository(session).create_resume(job.id, "res1.pdf", ".pdf", 1000)
        r2 = ResumeRepository(session).create_resume(job.id, "res2.pdf", ".pdf", 2000)
        session.flush()

        job_id = job.id
        r1_id = r1.id

        res1 = _make_dummy_result("an-multi-01", job.id, r1.id, score=80)
        res2 = _make_dummy_result("an-multi-02", job.id, r2.id, score=60)

        analysis_repo = AnalysisRepository(session)
        analysis_repo.save_analysis(res1)
        analysis_repo.save_analysis(res2)

    with session_scope(test_env) as session:
        analysis_repo = AnalysisRepository(session)
        by_resume = analysis_repo.get_analysis_by_resume_id(r1_id)
        assert by_resume is not None
        assert by_resume.analysis_id == "an-multi-01"

        all_for_job = analysis_repo.list_analyses_by_job_id(job_id)
        assert len(all_for_job) == 2
        assert {a.analysis_id for a in all_for_job} == {"an-multi-01", "an-multi-02"}


def test_to_presentation_dict(test_env):
    """Verify conversion to presentation dictionary includes joined file_name."""
    with session_scope(test_env) as session:
        job = JobRepository(session).create_job("Job for presentation dict test.")
        resume = ResumeRepository(session).create_resume(job.id, "alex_final.pdf", ".pdf", 6000)
        session.flush()

        ai_result = _make_dummy_result("an-pres-01", job.id, resume.id, score=78)
        analysis_repo = AnalysisRepository(session)
        analysis_repo.save_analysis(ai_result)

    with session_scope(test_env) as session:
        analysis_repo = AnalysisRepository(session)
        loaded = analysis_repo.get_analysis_by_id("an-pres-01")
        pres_dict = analysis_repo.to_presentation_dict(loaded)

        assert pres_dict["analysis_id"] == "an-pres-01"
        assert pres_dict["file_name"] == "alex_final.pdf"
        assert pres_dict["skill_match_percentage"] == 78
        assert pres_dict["fit_category"] == "Good Match"
        assert isinstance(pres_dict["required_skills"], list)


def test_independent_transactions_isolation(test_env):
    """Verify independent transactions: a failed commit does not roll back previously committed results."""
    # Transaction 1: Create Job and Resume 1, persist Analysis 1
    with session_scope(test_env) as s1:
        job = JobRepository(s1).create_job("Batch Job")
        r1 = ResumeRepository(s1).create_resume(job.id, "c1.pdf", ".pdf", 1000)
        s1.flush()

        job_id = job.id
        r1_id = r1.id

        AnalysisRepository(s1).save_analysis(_make_dummy_result("an-tx-01", job_id, r1_id, score=90))
        # Committed automatically on exit

    # Transaction 2: Create Resume 2, attempt to save failed analysis -> rolls back Transaction 2 only
    with pytest.raises(ValueError):
        with session_scope(test_env) as s2:
            r2 = ResumeRepository(s2).create_resume(job_id, "c2.pdf", ".pdf", 2000)
            s2.flush()
            # Attempt saving failed result triggers ValueError
            AnalysisRepository(s2).save_analysis(
                _make_dummy_result("an-tx-02", job_id, r2.id, status=AnalysisStatus.FAILED)
            )

    # Verification: Transaction 1 records remain intact and committed
    with session_scope(test_env) as s3:
        assert AnalysisRepository(s3).get_analysis_by_id("an-tx-01") is not None
        assert AnalysisRepository(s3).get_analysis_by_id("an-tx-02") is None
