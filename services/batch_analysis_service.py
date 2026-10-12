"""Batch analysis orchestration service.

Orchestrates the 12-step batch lifecycle:
1. Validates batch size (1 to 5).
2. Verifies JobModel exists and is in CREATED status.
3. Pre-creates ResumeModel records (NOT_STARTED).
4. Processes each resume in isolated per-resume transactional boundaries.
5. Manages extraction, AI request, parsing, scoring, and persistence.
6. Audits failures safely without creating incomplete analysis records.
7. Resolves final Job status (COMPLETED, PARTIALLY_COMPLETED, FAILED).
8. Returns a fully validated, consistent BatchAnalysisResult.
"""

import logging
from pathlib import PurePath
from typing import List, Optional, Tuple
import uuid

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ai.analysis_service import ResumeAnalysisService
from ai.exceptions import (
    AIConfigurationError,
    AIError,
    EmptyLLMResponseError,
    InvalidLLMResponseError,
    LLMProviderError,
    LLMTimeoutError,
    PromptBuildError,
    ResponseValidationError,
    ScoringError,
)
from ai.models import ResumeAnalysisRequest, ResumeAnalysisResult
from database.connection import session_scope
from database.enums import (
    DBAnalysisStatus,
    DBExtractionStatus,
    ErrorStage,
    JobStatus,
)
from database.models import JobModel
from database.repositories.analysis_repository import AnalysisRepository
from database.repositories.job_repository import JobRepository
from database.repositories.resume_repository import ResumeRepository
from document_processing.exceptions import (
    CorruptDocumentError,
    DocumentExtractionError,
    DocumentProcessingError,
    DocumentValidationError,
    EmptyFileError,
    FileTooLargeError,
    InsufficientTextError,
    OCRRequiredError,
    TextDecodingError,
    UnsupportedFileTypeError,
)
from document_processing.models import DocumentInput, ExtractedDocument
from document_processing.service import DocumentProcessingService
from services.enums import ProcessingStage
from services.exceptions import (
    BatchFinalizationError,
    BatchInitializationError,
    BatchSizeError,
    JobNotFoundError,
    JobNotProcessableError,
    PersistenceOperationError,
)
from services.models import BatchAnalysisRequest, BatchAnalysisResult, FailedResumeItem

logger = logging.getLogger(__name__)


class BatchAnalysisService:
    """Orchestrates end-to-end batch resume processing and AI evaluation.

    Follows strict dependency injection (refinement 9) and guarantees
    per-resume error isolation and transaction boundaries.
    """

    def __init__(
        self,
        doc_service: DocumentProcessingService,
        ai_service: ResumeAnalysisService,
        session_factory: sessionmaker[Session] | Engine,
    ) -> None:
        self.doc_service = doc_service
        self.ai_service = ai_service
        self.session_factory = session_factory

    def process_batch(self, request: BatchAnalysisRequest) -> BatchAnalysisResult:
        """Execute the batch evaluation workflow.

        Args:
            request: BatchAnalysisRequest containing job_id and 1 to 5 DocumentInput objects.

        Returns:
            BatchAnalysisResult with complete accounting and validated final job status.

        Raises:
            BatchSizeError: If file count is outside [1, 5].
            JobNotFoundError: If job_id does not exist.
            JobNotProcessableError: If job status is not CREATED.
            BatchInitializationError: If Phase 1 setup fails.
            BatchFinalizationError: If Phase 3 status update fails.
            PersistenceOperationError: If database persistence is completely broken.
        """
        # Validate batch size bounds (1 to 5 resumes) per FR-1 and Step 2
        file_count = len(request.files)
        if file_count < 1 or file_count > 5:
            raise BatchSizeError(
                f"Batch size must be between 1 and 5 resumes, received: {file_count}."
            )

        # =========================================================================
        # PHASE 1: Initialization & Resume Pre-creation (Refinements 2, 3)
        # =========================================================================
        created_resumes, job_description = self._initialize_batch(request)

        # =========================================================================
        # PHASE 2: Independent Resume Processing Loop (Refinements 4, 5, 7, 8)
        # =========================================================================
        successful_resume_ids: List[int] = []
        failed_items: List[FailedResumeItem] = []
        successful_analyses: List[ResumeAnalysisResult] = []

        for resume_id, doc_input in created_resumes:
            success, result_or_failed = self._process_single_resume(
                job_id=request.job_id,
                resume_id=resume_id,
                doc_input=doc_input,
                job_description=job_description,
                tech_q_count=request.technical_question_count,
                behav_q_count=request.behavioural_question_count,
            )

            if success:
                successful_resume_ids.append(resume_id)
                successful_analyses.append(result_or_failed)  # type: ignore[arg-type]
            else:
                failed_items.append(result_or_failed)  # type: ignore[arg-type]

        # =========================================================================
        # PHASE 3: Final Job Status Resolution (Refinements 10, 11)
        # =========================================================================
        final_job_status = self._finalize_batch(
            job_id=request.job_id,
            successful_count=len(successful_resume_ids),
            failed_count=len(failed_items),
        )

        return BatchAnalysisResult(
            job_id=request.job_id,
            total_count=len(created_resumes),
            successful_count=len(successful_resume_ids),
            failed_count=len(failed_items),
            successful_resume_ids=successful_resume_ids,
            failed_items=failed_items,
            final_job_status=final_job_status,
            analyses=successful_analyses,
        )

    def _initialize_batch(
        self,
        request: BatchAnalysisRequest,
    ) -> Tuple[List[Tuple[int, DocumentInput]], str]:
        """Validate job status, transition to PROCESSING, and pre-create Resume records."""
        try:
            with session_scope(self.session_factory) as session:
                job_repo = JobRepository(session)
                resume_repo = ResumeRepository(session)

                job = job_repo.get_job_by_id(request.job_id)
                if job is None:
                    raise JobNotFoundError(f"Job with ID {request.job_id} does not exist.")

                # Refinement 2: Process only when status is CREATED
                if job.status != JobStatus.CREATED.value:
                    raise JobNotProcessableError(
                        f"Job {request.job_id} cannot be processed because its status is "
                        f"'{job.status}'. Expected '{JobStatus.CREATED.value}'."
                    )

                # Refinement 1: Use persisted Job Description from JobModel
                job_description = job.job_description

                # Transition to PROCESSING
                job.status = JobStatus.PROCESSING.value

                # Pre-create all resume records with initial NOT_STARTED statuses (Refinement 4)
                created_resumes: List[Tuple[int, DocumentInput]] = []
                for doc_input in request.files:
                    suffix = PurePath(doc_input.file_name).suffix.lstrip(".").lower()
                    file_size = len(doc_input.content)

                    resume = resume_repo.create_resume(
                        job_id=request.job_id,
                        original_file_name=doc_input.file_name,
                        file_extension=suffix,
                        file_size=file_size,
                        extraction_status=DBExtractionStatus.NOT_STARTED,
                        analysis_status=DBAnalysisStatus.NOT_STARTED,
                    )
                    session.flush()
                    created_resumes.append((resume.id, doc_input))

                return created_resumes, job_description

        except (JobNotFoundError, JobNotProcessableError):
            raise
        except Exception as e:
            logger.exception("Phase 1 initialization failed for job %d: %s", request.job_id, e)
            raise BatchInitializationError(
                f"Failed to initialize batch for Job {request.job_id}: {e}", cause=e
            )

    def _process_single_resume(
        self,
        job_id: int,
        resume_id: int,
        doc_input: DocumentInput,
        job_description: str,
        tech_q_count: int,
        behav_q_count: int,
    ) -> Tuple[bool, ResumeAnalysisResult | FailedResumeItem]:
        """Process a single resume within an isolated transactional boundary."""
        current_stage = ProcessingStage.FILE_VALIDATION

        try:
            # -----------------------------------------------------------------
            # Step A: File Validation & Text Extraction
            # -----------------------------------------------------------------
            current_stage = ProcessingStage.TEXT_EXTRACTION
            extracted_doc: ExtractedDocument = self.doc_service.process_document(doc_input)

            # Refinement 4: After successful extraction: extraction_status = EXTRACTED, analysis_status = PENDING
            with session_scope(self.session_factory) as session:
                r_repo = ResumeRepository(session)
                r_repo.update_extraction_status(
                    resume_id=resume_id,
                    extraction_status=DBExtractionStatus.EXTRACTED,
                )
                r_repo.update_analysis_status(
                    resume_id=resume_id,
                    analysis_status=DBAnalysisStatus.PENDING,
                )

            # -----------------------------------------------------------------
            # Step B: AI Request Preparation & Status Transition
            # -----------------------------------------------------------------
            current_stage = ProcessingStage.AI_REQUEST

            # Refinement 4: Immediately before calling AI service: analysis_status = PROCESSING
            with session_scope(self.session_factory) as session:
                r_repo = ResumeRepository(session)
                r_repo.update_analysis_status(
                    resume_id=resume_id,
                    analysis_status=DBAnalysisStatus.PROCESSING,
                )

            # Refinement 5: Unique analysis_id per resume
            analysis_id = f"an-{uuid.uuid4().hex[:12]}"
            ai_request = ResumeAnalysisRequest(
                analysis_id=analysis_id,
                job_id=job_id,
                resume_id=resume_id,
                file_name=doc_input.file_name,
                job_description=job_description,
                resume_text=extracted_doc.text,
                technical_question_count=tech_q_count,
                behavioural_question_count=behav_q_count,
            )

            # -----------------------------------------------------------------
            # Step C: AI Analysis Service Call
            # -----------------------------------------------------------------
            ai_result = self.ai_service.analyze(ai_request)

            # -----------------------------------------------------------------
            # Step D: Persistence & Status Transition
            # -----------------------------------------------------------------
            current_stage = ProcessingStage.PERSISTENCE
            with session_scope(self.session_factory) as session:
                an_repo = AnalysisRepository(session)
                an_repo.save_analysis(ai_result)

                r_repo = ResumeRepository(session)
                r_repo.update_analysis_status(
                    resume_id=resume_id,
                    analysis_status=DBAnalysisStatus.COMPLETED,
                )

            logger.info(
                "Successfully analyzed and persisted resume %d (%s). Match: %s%%",
                resume_id,
                doc_input.file_name,
                ai_result.calculated_skill_match_percentage,
            )
            return True, ai_result

        except Exception as exc:
            logger.warning(
                "Resume %d (%s) failed at stage %s: %s",
                resume_id,
                doc_input.file_name,
                current_stage.value,
                exc,
            )
            failed_item = self._handle_resume_failure(
                resume_id=resume_id,
                file_name=doc_input.file_name,
                stage=current_stage,
                exception=exc,
            )
            return False, failed_item

    def _handle_resume_failure(
        self,
        resume_id: int,
        file_name: str,
        stage: ProcessingStage,
        exception: Exception,
    ) -> FailedResumeItem:
        """Map exception to safe diagnostics and record failure on ResumeModel."""
        # Classify stage, error code, and user message
        classified_stage, db_stage, error_code, safe_message = self._classify_error(stage, exception)

        # Determine target database statuses
        ext_status: Optional[DBExtractionStatus] = None
        an_status: Optional[DBAnalysisStatus] = None

        if db_stage == ErrorStage.VALIDATION:
            ext_status = DBExtractionStatus.VALIDATION_FAILED
            an_status = DBAnalysisStatus.NOT_STARTED
        elif db_stage == ErrorStage.EXTRACTION:
            ext_status = (
                DBExtractionStatus.OCR_REQUIRED
                if isinstance(exception, OCRRequiredError)
                else DBExtractionStatus.EXTRACTION_FAILED
            )
            an_status = DBAnalysisStatus.NOT_STARTED
        elif db_stage == ErrorStage.AI_ANALYSIS:
            # Extraction had succeeded
            ext_status = DBExtractionStatus.EXTRACTED
            an_status = DBAnalysisStatus.FAILED

        # Attempt to record failure on ResumeModel in dedicated transaction (Refinement 4, 8)
        try:
            with session_scope(self.session_factory) as session:
                r_repo = ResumeRepository(session)
                r_repo.record_failure(
                    resume_id=resume_id,
                    error_stage=db_stage,
                    error_message=safe_message,
                    extraction_status=ext_status,
                    analysis_status=an_status,
                )
        except Exception as db_err:
            logger.exception(
                "Failed to record failure for resume %d on database: %s", resume_id, db_err
            )
            # Refinement 8: If database is completely unavailable during PERSISTENCE, raise PersistenceOperationError
            if stage == ProcessingStage.PERSISTENCE:
                raise PersistenceOperationError(
                    f"Fatal database failure while recording persistence error for resume {resume_id}: {db_err}",
                    cause=db_err,
                )

        return FailedResumeItem(
            resume_id=resume_id,
            file_name=file_name,
            processing_stage=classified_stage,
            error_code=error_code,
            error_message=safe_message,
        )

    @staticmethod
    def _classify_error(
        stage: ProcessingStage,
        exc: Exception,
    ) -> Tuple[ProcessingStage, ErrorStage, str, str]:
        """Categorize an exception into processing stage, DB error stage, safe error code, and message."""
        # Validation Errors
        if isinstance(exc, UnsupportedFileTypeError):
            return (
                ProcessingStage.FILE_VALIDATION,
                ErrorStage.VALIDATION,
                "UNSUPPORTED_FILE_TYPE",
                "Unsupported file format. Only .pdf and .txt files are supported.",
            )
        if isinstance(exc, EmptyFileError):
            return (
                ProcessingStage.FILE_VALIDATION,
                ErrorStage.VALIDATION,
                "EMPTY_FILE",
                "File is empty (0 bytes). Cannot extract text.",
            )
        if isinstance(exc, FileTooLargeError):
            return (
                ProcessingStage.FILE_VALIDATION,
                ErrorStage.VALIDATION,
                "FILE_TOO_LARGE",
                "File size exceeds the maximum allowed limit of 5 MB.",
            )
        if isinstance(exc, DocumentValidationError):
            return (
                ProcessingStage.FILE_VALIDATION,
                ErrorStage.VALIDATION,
                "DOCUMENT_VALIDATION_ERROR",
                "Uploaded document failed validation checks.",
            )

        # Extraction Errors
        if isinstance(exc, OCRRequiredError):
            return (
                ProcessingStage.TEXT_EXTRACTION,
                ErrorStage.EXTRACTION,
                "OCR_REQUIRED",
                "Scanned or image-only PDF detected. OCR is required.",
            )
        if isinstance(exc, CorruptDocumentError):
            return (
                ProcessingStage.TEXT_EXTRACTION,
                ErrorStage.EXTRACTION,
                "CORRUPT_DOCUMENT",
                "The document is corrupted or malformed and could not be parsed.",
            )
        if isinstance(exc, TextDecodingError):
            return (
                ProcessingStage.TEXT_EXTRACTION,
                ErrorStage.EXTRACTION,
                "TEXT_DECODING_ERROR",
                "Text file could not be decoded with supported character encodings.",
            )
        if isinstance(exc, InsufficientTextError):
            return (
                ProcessingStage.TEXT_EXTRACTION,
                ErrorStage.EXTRACTION,
                "INSUFFICIENT_TEXT",
                "Extracted text contains fewer than 100 characters.",
            )
        if isinstance(exc, DocumentExtractionError):
            return (
                ProcessingStage.TEXT_EXTRACTION,
                ErrorStage.EXTRACTION,
                "DOCUMENT_EXTRACTION_ERROR",
                "Text extraction failed.",
            )

        # AI Layer Errors
        if isinstance(exc, AIConfigurationError):
            return (
                ProcessingStage.AI_REQUEST,
                ErrorStage.AI_ANALYSIS,
                "AI_CONFIGURATION_ERROR",
                "AI service configuration is missing or invalid.",
            )
        if isinstance(exc, LLMTimeoutError):
            return (
                ProcessingStage.AI_REQUEST,
                ErrorStage.AI_ANALYSIS,
                "LLM_TIMEOUT",
                "AI provider request timed out. Please retry.",
            )
        if isinstance(exc, EmptyLLMResponseError):
            return (
                ProcessingStage.AI_REQUEST,
                ErrorStage.AI_ANALYSIS,
                "EMPTY_LLM_RESPONSE",
                "AI provider returned an empty response.",
            )
        if isinstance(exc, (LLMProviderError, PromptBuildError)):
            return (
                ProcessingStage.AI_REQUEST,
                ErrorStage.AI_ANALYSIS,
                "LLM_PROVIDER_ERROR",
                "AI service provider call failed.",
            )
        if isinstance(exc, (InvalidLLMResponseError, ResponseValidationError)):
            return (
                ProcessingStage.AI_RESPONSE_VALIDATION,
                ErrorStage.AI_ANALYSIS,
                "AI_RESPONSE_VALIDATION_ERROR",
                "AI generated an invalid response structure.",
            )
        if isinstance(exc, ScoringError):
            return (
                ProcessingStage.SCORING,
                ErrorStage.AI_ANALYSIS,
                "SCORING_ERROR",
                "Deterministic skill scoring calculation failed.",
            )

        # Persistence Errors (Refinement 8)
        if stage == ProcessingStage.PERSISTENCE or isinstance(exc, (SQLAlchemyError, ValueError)):
            return (
                ProcessingStage.PERSISTENCE,
                ErrorStage.AI_ANALYSIS,
                "PERSISTENCE_ERROR",
                "Failed to persist candidate analysis in database.",
            )

        # Unexpected Errors
        return (
            ProcessingStage.UNEXPECTED,
            ErrorStage.AI_ANALYSIS,
            "UNEXPECTED_ERROR",
            "An unexpected error occurred during processing.",
        )

    def _finalize_batch(
        self,
        job_id: int,
        successful_count: int,
        failed_count: int,
    ) -> JobStatus:
        """Resolve and persist final job status based on batch outcome rules."""
        if failed_count == 0:
            final_status = JobStatus.COMPLETED
        elif successful_count > 0:
            final_status = JobStatus.PARTIALLY_COMPLETED
        else:
            final_status = JobStatus.FAILED

        try:
            with session_scope(self.session_factory) as session:
                job_repo = JobRepository(session)
                job_repo.update_job_status(job_id, final_status)
            return final_status
        except Exception as e:
            logger.exception("Failed to update final status for job %d: %s", job_id, e)
            raise BatchFinalizationError(
                f"Failed to update final status for Job {job_id}: {e}", cause=e
            )
