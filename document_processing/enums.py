"""Domain enumerations for the document-processing layer."""

from enum import Enum


class DocumentType(str, Enum):
    """Supported document formats for resume processing."""

    PDF = "pdf"
    TXT = "txt"


class ExtractionStatus(str, Enum):
    """Extraction outcomes for individual document processing."""

    EXTRACTED = "EXTRACTED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    OCR_REQUIRED = "OCR_REQUIRED"
