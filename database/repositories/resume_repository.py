"""Resume repository managing resume metadata, lifecycle statuses, and failure auditing."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.enums import DBAnalysisStatus, DBExtractionStatus, ErrorStage
from database.models import ResumeModel


class ResumeRepository:
    """Repository handling database operations for resumes.

    PRIVACY ENFORCEMENT: Only metadata, lifecycle states, and safe error details are persisted.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_resume(
        self,
        job_id: int,
        original_file_name: str,
        file_extension: str,
        file_size: int,
        extraction_status: DBExtractionStatus = DBExtractionStatus.NOT_STARTED,
        analysis_status: DBAnalysisStatus = DBAnalysisStatus.NOT_STARTED,
    ) -> ResumeModel:
        """Create a new resume record.

        Initial statuses default strictly to NOT_STARTED per architectural rules.
        """
        ext_status_val = (
            extraction_status.value
            if isinstance(extraction_status, DBExtractionStatus)
            else str(extraction_status)
        )
        an_status_val = (
            analysis_status.value
            if isinstance(analysis_status, DBAnalysisStatus)
            else str(analysis_status)
        )

        resume = ResumeModel(
            job_id=job_id,
            original_file_name=original_file_name.strip(),
            file_extension=file_extension.strip().lower(),
            file_size=file_size,
            extraction_status=ext_status_val,
            analysis_status=an_status_val,
        )
        self.session.add(resume)
        self.session.flush()
        return resume

    def get_resume_by_id(self, resume_id: int) -> Optional[ResumeModel]:
        """Retrieve a resume by its primary key ID."""
        stmt = select(ResumeModel).where(ResumeModel.id == resume_id)
        return self.session.scalar(stmt)

    def list_resumes_by_job(self, job_id: int) -> List[ResumeModel]:
        """Retrieve all resumes associated with a given job ID ordered by ID ascending."""
        stmt = (
            select(ResumeModel)
            .where(ResumeModel.job_id == job_id)
            .order_by(ResumeModel.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def update_extraction_status(
        self,
        resume_id: int,
        extraction_status: DBExtractionStatus | str,
        error_stage: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Optional[ResumeModel]:
        """Update extraction status and optional error details."""
        resume = self.get_resume_by_id(resume_id)
        if resume is None:
            return None

        status_val = (
            extraction_status.value
            if isinstance(extraction_status, DBExtractionStatus)
            else str(extraction_status)
        )
        resume.extraction_status = status_val
        if error_stage is not None:
            resume.error_stage = error_stage
        if error_message is not None:
            resume.error_message = error_message

        self.session.flush()
        return resume

    def update_analysis_status(
        self,
        resume_id: int,
        analysis_status: DBAnalysisStatus | str,
        error_stage: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Optional[ResumeModel]:
        """Update analysis status and optional error details."""
        resume = self.get_resume_by_id(resume_id)
        if resume is None:
            return None

        status_val = (
            analysis_status.value
            if isinstance(analysis_status, DBAnalysisStatus)
            else str(analysis_status)
        )
        resume.analysis_status = status_val
        if error_stage is not None:
            resume.error_stage = error_stage
        if error_message is not None:
            resume.error_message = error_message

        self.session.flush()
        return resume

    def record_failure(
        self,
        resume_id: int,
        error_stage: ErrorStage | str,
        error_message: str,
        extraction_status: Optional[DBExtractionStatus | str] = None,
        analysis_status: Optional[DBAnalysisStatus | str] = None,
    ) -> Optional[ResumeModel]:
        """Record an explicit processing or AI-analysis failure on the resume record."""
        resume = self.get_resume_by_id(resume_id)
        if resume is None:
            return None

        stage_val = (
            error_stage.value
            if isinstance(error_stage, ErrorStage)
            else str(error_stage)
        )
        resume.error_stage = stage_val
        resume.error_message = error_message

        if extraction_status is not None:
            resume.extraction_status = (
                extraction_status.value
                if isinstance(extraction_status, DBExtractionStatus)
                else str(extraction_status)
            )
        elif stage_val == ErrorStage.EXTRACTION.value:
            resume.extraction_status = DBExtractionStatus.EXTRACTION_FAILED.value
        elif stage_val == ErrorStage.VALIDATION.value:
            resume.extraction_status = DBExtractionStatus.VALIDATION_FAILED.value

        if analysis_status is not None:
            resume.analysis_status = (
                analysis_status.value
                if isinstance(analysis_status, DBAnalysisStatus)
                else str(analysis_status)
            )
        elif stage_val == ErrorStage.AI_ANALYSIS.value:
            resume.analysis_status = DBAnalysisStatus.FAILED.value

        self.session.flush()
        return resume
