"""Data models and serialization contracts for the AI analysis layer.

All models strictly use Pydantic v2 validation, support JSON serialization via
model_dump() / model_dump_json(), and remain completely independent of persistence ORMs.
"""

from datetime import datetime, timezone
from typing import Any, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ai.enums import AnalysisStatus, FitCategory


def _validate_non_empty_str(v: Any, field_name: str) -> str:
    """Helper to validate that a string field is not empty or whitespace-only."""
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return v.strip()


def _validate_id_field(v: Any, field_name: str) -> Union[int, str]:
    """Helper to validate an identifier as positive int or non-empty string."""
    if isinstance(v, int):
        if v <= 0:
            raise ValueError(f"{field_name} integer must be greater than zero")
        return v
    if isinstance(v, str):
        cleaned = v.strip()
        if not cleaned:
            raise ValueError(f"{field_name} string must not be blank")
        return cleaned
    raise ValueError(f"{field_name} must be a positive integer or non-empty string")


class ResumeAnalysisRequest(BaseModel):
    """Input contract provided by the document-processing layer."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    analysis_id: str = Field(
        ...,
        description="Unique identifier for this analysis run",
    )
    job_id: Union[int, str] = Field(
        ...,
        description="Identifier of the associated job description",
    )
    resume_id: Union[int, str] = Field(
        ...,
        description="Identifier of the associated candidate resume",
    )
    file_name: str = Field(
        ...,
        description="Original candidate resume filename for display and reporting",
    )
    job_description: str = Field(
        ...,
        min_length=50,
        description="Cleaned, plain-text Job Description (minimum 50 characters)",
    )
    resume_text: str = Field(
        ...,
        min_length=100,
        description="Cleaned, extracted resume text (minimum 100 characters)",
    )
    technical_question_count: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of technical interview questions requested",
    )
    behavioural_question_count: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Number of behavioural interview questions requested",
    )

    @field_validator("analysis_id", "file_name")
    @classmethod
    def validate_non_empty_strings(cls, v: str, info) -> str:
        return _validate_non_empty_str(v, info.field_name)

    @field_validator("job_id", "resume_id")
    @classmethod
    def validate_ids(cls, v: Union[int, str], info) -> Union[int, str]:
        return _validate_id_field(v, info.field_name)


class LLMRawAnalysisResponse(BaseModel):
    """Schema representing the expected raw structured response from the LLM."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    required_skills: list[str] = Field(
        default_factory=list,
        description="Core skills detected from the Job Description",
    )
    matching_skills: list[str] = Field(
        default_factory=list,
        description="Skills present in both JD requirements and resume evidence",
    )
    missing_skills: list[str] = Field(
        default_factory=list,
        description="JD-required skills not evidenced in the resume",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Candidate strengths directly evidenced in the resume",
    )
    improvement_areas: list[str] = Field(
        default_factory=list,
        description="Candidate gaps or development areas against the JD",
    )
    llm_skill_match_percentage: int = Field(
        ...,
        ge=0,
        le=100,
        description="LLM-estimated semantic skill match percentage (0-100)",
    )
    justification: str = Field(
        ...,
        min_length=1,
        description="Evidence-based reasoning explaining the match assessment",
    )
    technical_questions: list[str] = Field(
        default_factory=list,
        description="Technical interview questions tailored to JD and resume",
    )
    behavioural_questions: list[str] = Field(
        default_factory=list,
        description="Behavioural interview questions tailored to candidate evidence",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Model warnings for ambiguous, unevidenced, or missing details",
    )


class ResumeAnalysisResult(BaseModel):
    """Final validated output contract produced by the AI layer.

    This object is completely persistence-ready and directly serializable.
    """

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    analysis_id: str = Field(..., description="Unique analysis execution identifier")
    job_id: Union[int, str] = Field(..., description="Associated Job ID")
    resume_id: Union[int, str] = Field(..., description="Associated Resume ID")
    file_name: str = Field(..., description="Original candidate resume filename")
    status: AnalysisStatus = Field(
        default=AnalysisStatus.COMPLETED,
        description="Execution status of the analysis",
    )
    required_skills: list[str] = Field(
        default_factory=list,
        description="Deduplicated required skills detected from the JD",
    )
    matching_skills: list[str] = Field(
        default_factory=list,
        description="Deduplicated matching skills evidenced in the resume",
    )
    missing_skills: list[str] = Field(
        default_factory=list,
        description="Deduplicated missing skills not found in the resume",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Validated candidate strengths",
    )
    improvement_areas: list[str] = Field(
        default_factory=list,
        description="Validated candidate improvement areas",
    )
    calculated_skill_match_percentage: int = Field(
        ...,
        ge=0,
        le=100,
        description="Deterministic integer percentage calculated by Python",
    )
    llm_skill_match_percentage: int = Field(
        ...,
        ge=0,
        le=100,
        description="Model-estimated semantic skill match percentage",
    )
    fit_category: FitCategory = Field(
        ...,
        description="Deterministic fit category: 'Good Match', 'Average Match', or 'Poor Match'",
    )
    justification: str = Field(
        ...,
        min_length=1,
        description="Clear justification supporting the assessment",
    )
    technical_questions: list[str] = Field(
        ...,
        description="Exactly five tailored technical interview questions",
    )
    behavioural_questions: list[str] = Field(
        ...,
        description="Exactly two tailored behavioural interview questions",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Warnings accumulated during analysis and validation",
    )
    provider_name: str = Field(
        ...,
        description="Name of the LLM provider utilized (e.g. 'mock', 'gep')",
    )
    model_name: str = Field(
        ...,
        description="Name of the specific model invoked",
    )
    prompt_version: str = Field(
        ...,
        description="Version string of the prompt template utilized",
    )
    completed_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO 8601 UTC timestamp of analysis completion",
    )
