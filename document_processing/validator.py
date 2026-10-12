"""Validation logic for document uploads and Job Description inputs.

Enforces FR-1 and FR-2 business rules (file type, size bounds, and JD length constraints).
"""

from pathlib import PurePath
from typing import Optional

from document_processing.config import DEFAULT_DOC_CONFIG, DocumentProcessingConfig
from document_processing.enums import DocumentType
from document_processing.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    JobDescriptionValidationError,
    UnsupportedFileTypeError,
)
from document_processing.models import DocumentInput, ValidatedJobDescription


class DocumentValidator:
    """Validates in-memory document inputs and Job Description text."""

    def __init__(self, config: Optional[DocumentProcessingConfig] = None) -> None:
        self.config = config or DEFAULT_DOC_CONFIG

    def validate_document_input(self, document_input: DocumentInput) -> DocumentType:
        """Validate in-memory document input structure, extension, and byte size.

        Returns:
            Resolved DocumentType (PDF or TXT)

        Raises:
            UnsupportedFileTypeError: If file extension is not .pdf or .txt.
            EmptyFileError: If file byte size is 0.
            FileTooLargeError: If file byte size exceeds configured max limit.
        """
        # 1. Validate file extension
        suffix = PurePath(document_input.file_name).suffix.lower()
        if not suffix or suffix not in self.config.allowed_extensions:
            raise UnsupportedFileTypeError(
                f"Unsupported file extension '{suffix}'. Only .pdf and .txt files are supported."
            )

        doc_type = DocumentType.PDF if suffix == ".pdf" else DocumentType.TXT

        # 2. Validate byte size
        actual_size = len(document_input.content)
        if actual_size == 0:
            raise EmptyFileError(
                f"File '{document_input.file_name}' is empty (0 bytes). Cannot extract text."
            )

        if actual_size > self.config.max_file_size_bytes:
            max_mb = self.config.max_file_size_bytes / (1024 * 1024)
            actual_mb = actual_size / (1024 * 1024)
            raise FileTooLargeError(
                f"File '{document_input.file_name}' ({actual_mb:.2f} MB) exceeds maximum allowed size of {max_mb:.1f} MB."
            )

        return doc_type

    def validate_job_description(
        self,
        text: str,
        job_title: Optional[str] = None,
    ) -> ValidatedJobDescription:
        """Validate and normalize Job Description text per FR-2 requirements.

        Returns:
            ValidatedJobDescription

        Raises:
            JobDescriptionValidationError: If text is empty or below minimum character threshold.
        """
        if not isinstance(text, str):
            raise JobDescriptionValidationError("Job Description must be a string")

        # Normalize whitespace
        cleaned = " ".join(text.split()).strip()

        if not cleaned:
            raise JobDescriptionValidationError("Job Description cannot be empty.")

        if len(cleaned) < self.config.min_jd_char_count:
            raise JobDescriptionValidationError(
                f"Job Description is too short ({len(cleaned)} characters). Minimum {self.config.min_jd_char_count} characters required."
            )

        if len(cleaned) > self.config.max_input_char_count:
            cleaned = cleaned[: self.config.max_input_char_count]

        return ValidatedJobDescription(
            text=cleaned,
            character_count=len(cleaned),
            job_title=job_title.strip() if job_title else None,
        )
