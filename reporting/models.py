"""Pydantic data models for the PDF reporting layer.

Enforces refinements 3, 4, 6, and 8:
- Strict validation of questions counts (5 technical, 2 behavioural), non-empty fields, and score bounds.
- Fallback display title 'Untitled Job' when job_title is missing.
- Consistency validation for binary ReportOutput (PDF magic bytes, file extensions, size checks).
"""

from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CandidateReportItem(BaseModel):
    """Detached data model representing an individual candidate evaluation."""

    model_config = ConfigDict(extra="forbid")

    resume_id: int = Field(..., gt=0, description="Database Resume ID")
    file_name: str = Field(..., min_length=1, description="Original candidate resume filename")
    analysis_id: str = Field(..., min_length=1, description="Unique analysis run identifier")
    calculated_skill_match_percentage: int = Field(
        ..., ge=0, le=100, description="Deterministic skill match score (0-100)"
    )
    llm_skill_match_percentage: int = Field(
        ..., ge=0, le=100, description="LLM estimated semantic score (0-100)"
    )
    fit_category: str = Field(..., min_length=1, description="Good, Average, or Poor Match")
    justification: str = Field(..., min_length=1, description="Evidence-based justification")
    required_skills: List[str] = Field(default_factory=list)
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    improvement_areas: List[str] = Field(default_factory=list)
    technical_questions: List[str] = Field(..., description="Tailored technical interview questions")
    behavioural_questions: List[str] = Field(..., description="Tailored behavioural interview questions")
    warnings: List[str] = Field(default_factory=list)
    provider_name: str = Field(..., min_length=1)
    model_name: str = Field(..., min_length=1)
    prompt_version: str = Field(..., min_length=1)
    completed_at: str = Field(..., min_length=1)

    @field_validator("technical_questions")
    @classmethod
    def validate_technical_question_count(cls, v: List[str]) -> List[str]:
        """Enforce exactly 5 technical questions per refinement 8."""
        if len(v) != 5:
            raise ValueError(f"Candidate report item must contain exactly 5 technical questions, got {len(v)}.")
        return v

    @field_validator("behavioural_questions")
    @classmethod
    def validate_behavioural_question_count(cls, v: List[str]) -> List[str]:
        """Enforce exactly 2 behavioural questions per refinement 8."""
        if len(v) != 2:
            raise ValueError(f"Candidate report item must contain exactly 2 behavioural questions, got {len(v)}.")
        return v


class FailedResumeReportItem(BaseModel):
    """Detached data model representing an unevaluated / failed resume."""

    model_config = ConfigDict(extra="forbid")

    resume_id: int = Field(..., gt=0)
    file_name: str = Field(..., min_length=1)
    extraction_status: str
    analysis_status: str
    error_stage: str = Field(default="UNKNOWN")
    error_message: str = Field(default="The file could not be analysed successfully.")


class ReportInput(BaseModel):
    """Root input container for PDF generation."""

    model_config = ConfigDict(extra="forbid")

    job_id: int = Field(..., gt=0)
    job_title: Optional[str] = None
    job_description: str = Field(..., min_length=1)
    job_status: str = Field(..., min_length=1)
    created_at: str = Field(..., min_length=1)
    report_generated_at: str = Field(..., min_length=1)
    candidates: List[CandidateReportItem] = Field(..., min_length=1)
    failed_resumes: List[FailedResumeReportItem] = Field(default_factory=list)

    @property
    def display_job_title(self) -> str:
        """Return 'Untitled Job' when job_title is missing or blank per refinement 6."""
        if self.job_title and self.job_title.strip():
            return self.job_title.strip()
        return "Untitled Job"


class ReportOutput(BaseModel):
    """In-memory binary container for generated PDF artifacts."""

    model_config = ConfigDict(extra="forbid")

    file_name: str
    mime_type: str = "application/pdf"
    content: bytes
    byte_size: int
    generated_at: str

    @model_validator(mode="after")
    def validate_report_output_consistency(self) -> "ReportOutput":
        """Validate output consistency per refinement 3."""
        if self.byte_size != len(self.content):
            raise ValueError(
                f"byte_size ({self.byte_size}) must equal length of content ({len(self.content)})."
            )

        if self.byte_size <= 0:
            raise ValueError("byte_size must be greater than zero.")

        if self.mime_type != "application/pdf":
            raise ValueError(f"mime_type must be 'application/pdf', got: {self.mime_type!r}.")

        if not self.file_name.endswith(".pdf"):
            raise ValueError(f"file_name must end with '.pdf', got: {self.file_name!r}.")

        if not self.content.startswith(b"%PDF"):
            raise ValueError("content must start with standard PDF signature header '%PDF'.")

        return self
