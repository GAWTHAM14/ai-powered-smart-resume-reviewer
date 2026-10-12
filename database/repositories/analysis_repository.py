"""Analysis repository providing persistence and mapping for ResumeAnalysisResult."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.enums import AnalysisStatus, FitCategory
from ai.models import ResumeAnalysisResult
from database.models import CandidateAnalysisModel


def parse_numeric_id(val: Union[int, str], field_name: str) -> int:
    """Validate and convert an identifier to integer at the persistence boundary.

    Accepts integer IDs directly and converts numeric strings (e.g. '42' -> 42).
    Rejects non-numeric strings (e.g. 'job-101') per architectural refinement 5.
    """
    if isinstance(val, int):
        if val <= 0:
            raise ValueError(f"{field_name} must be greater than zero, got: {val}")
        return val

    if isinstance(val, str):
        cleaned = val.strip()
        if cleaned.isdigit():
            parsed = int(cleaned)
            if parsed <= 0:
                raise ValueError(f"{field_name} must be greater than zero, got: {val}")
            return parsed

    raise ValueError(
        f"{field_name} must be a positive integer or numeric string; non-numeric value rejected: {val!r}"
    )


class AnalysisRepository:
    """Repository handling persistence of successfully validated AI analysis results."""

    parse_numeric_id = staticmethod(parse_numeric_id)

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_analysis(self, result: ResumeAnalysisResult) -> CandidateAnalysisModel:
        """Persist a successfully validated ResumeAnalysisResult into candidate_analyses.

        Enforces architectural refinements 4 and 5:
        - Only COMPLETED analyses are persisted in candidate_analyses.
        - Numeric IDs are strictly validated and converted.
        - Skill match percentage maps from calculated_skill_match_percentage.
        """
        # Refinement 4: Reject failed analysis persistence into candidate_analyses
        status_str = result.status.value if isinstance(result.status, AnalysisStatus) else str(result.status)
        if status_str != AnalysisStatus.COMPLETED.value:
            raise ValueError(
                f"Cannot persist CandidateAnalysisModel for non-completed analysis (status: '{status_str}'). "
                "AI failures must be recorded on ResumeModel instead."
            )

        # Refinement 5: Validate and convert numeric IDs
        job_id = parse_numeric_id(result.job_id, "job_id")
        resume_id = parse_numeric_id(result.resume_id, "resume_id")

        # Parse completed_at timestamp
        if isinstance(result.completed_at, str):
            try:
                completed_dt = datetime.fromisoformat(result.completed_at)
            except Exception:
                completed_dt = datetime.now(timezone.utc)
        elif isinstance(result.completed_at, datetime):
            completed_dt = result.completed_at
        else:
            completed_dt = datetime.now(timezone.utc)

        fit_cat_str = (
            result.fit_category.value
            if isinstance(result.fit_category, FitCategory)
            else str(result.fit_category)
        )

        analysis = CandidateAnalysisModel(
            analysis_id=result.analysis_id,
            job_id=job_id,
            resume_id=resume_id,
            status=status_str,
            skill_match_percentage=result.calculated_skill_match_percentage,
            llm_skill_match_percentage=result.llm_skill_match_percentage,
            fit_category=fit_cat_str,
            justification=result.justification,
            required_skills=list(result.required_skills),
            matching_skills=list(result.matching_skills),
            missing_skills=list(result.missing_skills),
            strengths=list(result.strengths),
            improvement_areas=list(result.improvement_areas),
            technical_questions=list(result.technical_questions),
            behavioural_questions=list(result.behavioural_questions),
            warnings=list(result.warnings),
            provider_name=result.provider_name,
            model_name=result.model_name,
            prompt_version=result.prompt_version,
            completed_at=completed_dt,
        )

        self.session.add(analysis)
        self.session.flush()
        return analysis

    def get_analysis_by_id(self, analysis_id: str) -> Optional[CandidateAnalysisModel]:
        """Retrieve an analysis record by its correlation analysis_id."""
        stmt = select(CandidateAnalysisModel).where(CandidateAnalysisModel.analysis_id == analysis_id)
        return self.session.scalar(stmt)

    def get_analysis_by_resume_id(self, resume_id: int) -> Optional[CandidateAnalysisModel]:
        """Retrieve an analysis record associated with a given resume ID."""
        stmt = select(CandidateAnalysisModel).where(CandidateAnalysisModel.resume_id == resume_id)
        return self.session.scalar(stmt)

    def list_analyses_by_job_id(self, job_id: int) -> List[CandidateAnalysisModel]:
        """Retrieve all candidate analyses for a given job ID ordered by ID ascending."""
        stmt = (
            select(CandidateAnalysisModel)
            .where(CandidateAnalysisModel.job_id == job_id)
            .order_by(CandidateAnalysisModel.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    @staticmethod
    def to_presentation_dict(analysis: CandidateAnalysisModel) -> Dict[str, Any]:
        """Convert a stored CandidateAnalysisModel into a presentation-friendly dictionary."""
        file_name = analysis.resume.original_file_name if analysis.resume else "unknown"
        return {
            "analysis_id": analysis.analysis_id,
            "job_id": analysis.job_id,
            "resume_id": analysis.resume_id,
            "file_name": file_name,
            "status": analysis.status,
            "skill_match_percentage": analysis.skill_match_percentage,
            "llm_skill_match_percentage": analysis.llm_skill_match_percentage,
            "fit_category": analysis.fit_category,
            "justification": analysis.justification,
            "required_skills": list(analysis.required_skills),
            "matching_skills": list(analysis.matching_skills),
            "missing_skills": list(analysis.missing_skills),
            "strengths": list(analysis.strengths),
            "improvement_areas": list(analysis.improvement_areas),
            "technical_questions": list(analysis.technical_questions),
            "behavioural_questions": list(analysis.behavioural_questions),
            "warnings": list(analysis.warnings),
            "provider_name": analysis.provider_name,
            "model_name": analysis.model_name,
            "prompt_version": analysis.prompt_version,
            "completed_at": analysis.completed_at.isoformat(),
        }
