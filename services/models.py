"""Pydantic data models for application and batch analysis services."""

from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai.models import ResumeAnalysisResult
from database.enums import JobStatus
from document_processing.models import DocumentInput
from services.enums import ProcessingStage
from services.exceptions import BatchSizeError


class FailedResumeItem(BaseModel):
    """Structured record of an individual resume processing failure."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    resume_id: Optional[int] = Field(
        default=None,
        description="Database resume ID if record was created prior to failure",
    )
    file_name: str = Field(..., description="Original candidate resume filename")
    processing_stage: ProcessingStage = Field(
        ...,
        description="Lifecycle stage where failure was detected",
    )
    error_code: str = Field(..., description="Safe machine-readable error classification")
    error_message: str = Field(..., description="Sanitized, user-safe error message")


class BatchAnalysisRequest(BaseModel):
    """Input contract for orchestrating a resume batch.

    Per architectural refinement 1, the Job Description is never overridden here;
    it must be retrieved from the validated JobModel associated with job_id.
    """

    model_config = ConfigDict(extra="forbid")

    job_id: int = Field(..., gt=0, description="Target persisted job identifier")
    files: List[DocumentInput] = Field(
        ...,
        description="Batch collection of uploaded resume document objects (1 to 5)",
    )
    technical_question_count: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of tailored technical questions to request from AI",
    )
    behavioural_question_count: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Number of tailored behavioural questions to request from AI",
    )




class BatchAnalysisResult(BaseModel):
    """Final output contract returned after batch execution completes."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    job_id: int = Field(..., gt=0)
    total_count: int = Field(..., ge=0)
    successful_count: int = Field(..., ge=0)
    failed_count: int = Field(..., ge=0)
    successful_resume_ids: List[int] = Field(default_factory=list)
    failed_items: List[FailedResumeItem] = Field(default_factory=list)
    final_job_status: JobStatus = Field(...)
    analyses: List[ResumeAnalysisResult] = Field(
        default_factory=list,
        description="Validated in-memory analysis results for immediately displaying successful items",
    )

    @model_validator(mode="after")
    def validate_result_consistency(self) -> "BatchAnalysisResult":
        """Verify internal consistency of batch accounting and job status per refinement 11."""
        # 1. Count reconciliations
        if self.total_count != self.successful_count + self.failed_count:
            raise ValueError(
                f"total_count ({self.total_count}) must equal successful_count ({self.successful_count}) "
                f"+ failed_count ({self.failed_count})."
            )

        if self.successful_count != len(self.successful_resume_ids):
            raise ValueError(
                f"successful_count ({self.successful_count}) does not match length of "
                f"successful_resume_ids ({len(self.successful_resume_ids)})."
            )

        if self.failed_count != len(self.failed_items):
            raise ValueError(
                f"failed_count ({self.failed_count}) does not match length of "
                f"failed_items ({len(self.failed_items)})."
            )

        # 2. No duplicate successful resume IDs
        if len(set(self.successful_resume_ids)) != len(self.successful_resume_ids):
            raise ValueError("successful_resume_ids must not contain duplicate IDs.")

        # 3. A resume cannot appear in both success and failure lists
        success_set = set(self.successful_resume_ids)
        for item in self.failed_items:
            if item.resume_id is not None and item.resume_id in success_set:
                raise ValueError(
                    f"Resume ID {item.resume_id} appears in both successful and failed lists."
                )

        # 4. Final job status validation
        status_val = (
            self.final_job_status.value
            if isinstance(self.final_job_status, JobStatus)
            else str(self.final_job_status)
        )

        if status_val == JobStatus.COMPLETED.value and self.failed_count != 0:
            raise ValueError(
                f"JobStatus COMPLETED requires failed_count == 0, got {self.failed_count}."
            )

        if status_val == JobStatus.PARTIALLY_COMPLETED.value:
            if self.successful_count == 0 or self.failed_count == 0:
                raise ValueError(
                    "JobStatus PARTIALLY_COMPLETED requires both successful_count > 0 and failed_count > 0."
                )

        if status_val == JobStatus.FAILED.value and self.successful_count != 0:
            raise ValueError(
                f"JobStatus FAILED requires successful_count == 0, got {self.successful_count}."
            )

        return self


class JobSummary(BaseModel):
    """Aggregate summary of a Job and its candidate evaluations."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    job_id: int
    job_title: Optional[str]
    job_description: str
    status: JobStatus
    total_resumes: int
    completed_analyses: int
    failed_resumes: int
    created_at: str
    updated_at: str
