"""Pydantic data contracts for document processing and validation.

All contracts are in-memory, decoupled from disk paths, and serialization-ready.
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from document_processing.enums import DocumentType, ExtractionStatus


class DocumentInput(BaseModel):
    """Generic in-memory input contract for single resume document processing.

    Accepts binary content directly from upload streams (e.g. Streamlit BytesIO)
    or memory buffers, preventing direct disk coupling.
    """

    model_config = ConfigDict(extra="forbid")

    file_name: str = Field(
        ...,
        min_length=1,
        description="Original name of the uploaded document file",
    )
    content: bytes = Field(
        ...,
        description="Raw document bytes held in memory",
    )
    content_type: Optional[str] = Field(
        default=None,
        description="Optional MIME type reported by the client or uploader",
    )
    reported_file_size: Optional[int] = Field(
        default=None,
        ge=0,
        description="Optional reported file size in bytes from upload headers",
    )

    @field_validator("file_name")
    @classmethod
    def validate_file_name_not_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("file_name must not be empty or whitespace-only")
        return cleaned


class ExtractedDocument(BaseModel):
    """Result of successful text extraction from a candidate resume document."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    file_name: str = Field(..., description="Original candidate resume filename")
    document_type: DocumentType = Field(..., description="Detected format: PDF or TXT")
    status: ExtractionStatus = Field(
        default=ExtractionStatus.EXTRACTED,
        description="Outcome status of the extraction",
    )
    text: str = Field(..., min_length=1, description="Cleaned, normalized extracted text")
    character_count: int = Field(..., ge=1, description="Total characters in cleaned text")
    page_count: Optional[int] = Field(
        default=None,
        ge=1,
        description="Total page count for multi-page documents (e.g. PDF)",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Processing warnings (e.g. sparse pages or decoding fallbacks)",
    )


class JobDescriptionInput(BaseModel):
    """Raw input container for Job Description text before validation."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., description="Raw Job Description text provided by reviewer")
    job_title: Optional[str] = Field(default=None, description="Optional job title")


class ValidatedJobDescription(BaseModel):
    """Validated, normalized Job Description text ready for AI evaluation."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=50, description="Normalized Job Description text")
    character_count: int = Field(..., ge=50, description="Total character count")
    job_title: Optional[str] = Field(default=None, description="Optional job title")
