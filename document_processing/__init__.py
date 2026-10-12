"""Document-Processing Layer for AI-Powered Smart Resume Reviewer.

Provides in-memory text extraction from PDF and TXT resumes, Job Description
validation, scanned/image-only PDF detection, and whitespace normalization.
"""

from document_processing.config import DEFAULT_DOC_CONFIG, DocumentProcessingConfig
from document_processing.enums import DocumentType, ExtractionStatus
from document_processing.exceptions import (
    CorruptDocumentError,
    DocumentExtractionError,
    DocumentProcessingError,
    DocumentValidationError,
    EmptyFileError,
    FileTooLargeError,
    InsufficientTextError,
    JobDescriptionValidationError,
    OCRRequiredError,
    TextDecodingError,
    UnsupportedFileTypeError,
)
from document_processing.extractor import DocumentExtractor
from document_processing.models import (
    DocumentInput,
    ExtractedDocument,
    JobDescriptionInput,
    ValidatedJobDescription,
)
from document_processing.service import DocumentProcessingService
from document_processing.validator import DocumentValidator

__all__ = [
    "DEFAULT_DOC_CONFIG",
    "CorruptDocumentError",
    "DocumentExtractionError",
    "DocumentExtractor",
    "DocumentInput",
    "DocumentProcessingConfig",
    "DocumentProcessingError",
    "DocumentProcessingService",
    "DocumentType",
    "DocumentValidationError",
    "DocumentValidator",
    "EmptyFileError",
    "ExtractedDocument",
    "ExtractionStatus",
    "FileTooLargeError",
    "InsufficientTextError",
    "JobDescriptionInput",
    "JobDescriptionValidationError",
    "OCRRequiredError",
    "TextDecodingError",
    "UnsupportedFileTypeError",
    "ValidatedJobDescription",
]
