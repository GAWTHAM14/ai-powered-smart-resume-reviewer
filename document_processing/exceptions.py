"""Custom exceptions for the document-processing layer.

All exceptions provide user-safe messages, prevent candidate data leakage,
and preserve underlying root causes for diagnostics.
"""

from typing import Optional


class DocumentProcessingError(Exception):
    """Base exception for all document processing errors."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause
        if cause is not None and self.__cause__ is None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


# Validation Errors (Corresponds to VALIDATION_FAILED)
class DocumentValidationError(DocumentProcessingError):
    """Raised when an uploaded document fails structural or file-level validation."""


class UnsupportedFileTypeError(DocumentValidationError):
    """Raised when a file extension is not .pdf or .txt."""


class EmptyFileError(DocumentValidationError):
    """Raised when an uploaded file contains 0 bytes or only whitespace."""


class FileTooLargeError(DocumentValidationError):
    """Raised when an uploaded file exceeds the maximum permitted size (5 MB)."""


# Extraction Errors (Corresponds to EXTRACTION_FAILED / OCR_REQUIRED)
class DocumentExtractionError(DocumentProcessingError):
    """Raised when document content parsing or text extraction fails."""


class CorruptDocumentError(DocumentExtractionError):
    """Raised when a PDF or document is malformed or corrupted."""


class TextDecodingError(DocumentExtractionError):
    """Raised when a text file cannot be decoded with supported encodings."""


class OCRRequiredError(DocumentExtractionError):
    """Raised when a PDF is image-only or scanned, requiring OCR which is out of POC scope."""


class InsufficientTextError(DocumentExtractionError):
    """Raised when extracted document text falls below the minimum meaningful threshold."""


# Job Description Validation Errors
class JobDescriptionValidationError(DocumentProcessingError):
    """Raised when Job Description input fails content or length constraints."""
