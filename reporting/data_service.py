"""Reporting data service for loading detached report models from SQLite.

Enforces refinements 2, 6, 8, 9, 11, and 12:
- Verifies job existence and eligibility (COMPLETED or PARTIALLY_COMPLETED with >= 1 analysis).
- Maps missing or nullable error fields safely to 'UNKNOWN' and user-safe defaults.
- Converts all database rows into detached Pydantic reporting models.
- Closes the database session before returning so the PDF generator receives zero ORM entities.
"""

from datetime import datetime, timezone
from typing import List
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.connection import session_scope
from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from reporting.exceptions import (
    NoSuccessfulAnalysesError,
    ReportDataError,
    ReportJobNotFoundError,
    ReportNotEligibleError,
)
from reporting.models import (
    CandidateReportItem,
    FailedResumeReportItem,
    ReportInput,
)


class ReportingDataService:
    """Service responsible for querying SQLite and assembling validated ReportInput contracts."""

    def __init__(self, session_factory: sessionmaker[Session] | Engine) -> None:
        self.session_factory = session_factory

    def get_report_data(self, job_id: int) -> ReportInput:
        """Query SQLite and build a complete detached ReportInput model.

        Args:
            job_id: Database Job primary key identifier.

        Returns:
            Validated ReportInput ready for PDF generation.

        Raises:
            ReportJobNotFoundError: If job does not exist.
            ReportNotEligibleError: If job status is CREATED, PROCESSING, FAILED, or ARCHIVED.
            NoSuccessfulAnalysesError: If job has zero completed candidate analyses.
            ReportDataError: If persisted data fails Pydantic schema validation.
        """
        with session_scope(self.session_factory) as session:
            job_repo = JobRepository(session)
            analysis_repo = AnalysisRepository(session)
            resume_repo = ResumeRepository(session)

            # 1. Verify Job existence
            job = job_repo.get_job_by_id(job_id)
            if job is None:
                raise ReportJobNotFoundError(f"Job with ID {job_id} was not found.")

            # 2. Check Job Status Eligibility (Refinement 11)
            eligible_statuses = {
                JobStatus.COMPLETED.value,
                JobStatus.PARTIALLY_COMPLETED.value,
            }
            if job.status not in eligible_statuses:
                raise ReportNotEligibleError(
                    f"Job #{job_id} is in status '{job.status}' which is not eligible for PDF reporting. "
                    "Reports can only be generated for COMPLETED or PARTIALLY_COMPLETED evaluations."
                )

            # 3. Load completed analyses
            orm_analyses = analysis_repo.list_analyses_by_job_id(job_id)
            if not orm_analyses:
                raise NoSuccessfulAnalysesError(
                    f"Job #{job_id} does not have any successfully evaluated candidate analyses."
                )

            # Detach and convert candidate analyses (Refinement 8, 12)
            candidate_items: List[CandidateReportItem] = []
            try:
                for a in orm_analyses:
                    file_name = a.resume.original_file_name if a.resume else "unknown"
                    candidate_items.append(
                        CandidateReportItem(
                            resume_id=a.resume_id,
                            file_name=file_name,
                            analysis_id=a.analysis_id,
                            calculated_skill_match_percentage=a.skill_match_percentage,
                            llm_skill_match_percentage=a.llm_skill_match_percentage,
                            fit_category=a.fit_category,
                            justification=a.justification,
                            required_skills=list(a.required_skills),
                            matching_skills=list(a.matching_skills),
                            missing_skills=list(a.missing_skills),
                            strengths=list(a.strengths),
                            improvement_areas=list(a.improvement_areas),
                            technical_questions=list(a.technical_questions),
                            behavioural_questions=list(a.behavioural_questions),
                            warnings=list(a.warnings),
                            provider_name=a.provider_name,
                            model_name=a.model_name,
                            prompt_version=a.prompt_version,
                            completed_at=a.completed_at.isoformat(),
                        )
                    )
            except Exception as exc:
                raise ReportDataError(
                    f"Failed to validate persisted candidate analysis data for Job #{job_id}: {exc}",
                    cause=exc,
                )

            # 4. Load failed / incomplete resume records
            all_resumes = resume_repo.list_resumes_by_job(job_id)
            failed_items: List[FailedResumeReportItem] = []
            for r in all_resumes:
                is_failed_analysis = r.analysis_status == DBAnalysisStatus.FAILED.value
                is_failed_extraction = r.extraction_status in (
                    DBExtractionStatus.EXTRACTION_FAILED.value,
                    DBExtractionStatus.VALIDATION_FAILED.value,
                    DBExtractionStatus.OCR_REQUIRED.value,
                )

                if is_failed_analysis or is_failed_extraction:
                    # Refinement 2: Map missing/nullable error fields safely
                    safe_stage = (r.error_stage or "").strip() or "UNKNOWN"
                    safe_message = (r.error_message or "").strip() or "The file could not be analysed successfully."

                    failed_items.append(
                        FailedResumeReportItem(
                            resume_id=r.id,
                            file_name=r.original_file_name,
                            extraction_status=r.extraction_status,
                            analysis_status=r.analysis_status,
                            error_stage=safe_stage,
                            error_message=safe_message,
                        )
                    )

            # 5. Build detached ReportInput
            now_iso = datetime.now(timezone.utc).isoformat()
            return ReportInput(
                job_id=job.id,
                job_title=job.job_title,
                job_description=job.job_description,
                job_status=job.status,
                created_at=job.created_at.isoformat(),
                report_generated_at=now_iso,
                candidates=candidate_items,
                failed_resumes=failed_items,
            )
