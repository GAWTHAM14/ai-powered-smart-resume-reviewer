"""Persistence-layer lifecycle enumerations."""

from enum import Enum


class JobStatus(str, Enum):
    """Job processing lifecycle states."""

    CREATED = "CREATED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"
    ARCHIVED = "ARCHIVED"


class DBExtractionStatus(str, Enum):
    """Resume document extraction lifecycle states in the database."""

    NOT_STARTED = "NOT_STARTED"
    EXTRACTED = "EXTRACTED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    OCR_REQUIRED = "OCR_REQUIRED"


class DBAnalysisStatus(str, Enum):
    """Resume AI-analysis lifecycle states in the database."""

    NOT_STARTED = "NOT_STARTED"
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ErrorStage(str, Enum):
    """Pipeline failure stage indicators."""

    VALIDATION = "VALIDATION"
    EXTRACTION = "EXTRACTION"
    AI_ANALYSIS = "AI_ANALYSIS"
