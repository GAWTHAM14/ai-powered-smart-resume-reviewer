"""Lifecycle and pipeline stage enumerations for application and batch services."""

from enum import Enum


class ProcessingStage(str, Enum):
    """Execution stages tracked during batch resume processing."""

    INITIALIZATION = "INITIALIZATION"
    FILE_VALIDATION = "FILE_VALIDATION"
    TEXT_EXTRACTION = "TEXT_EXTRACTION"
    AI_REQUEST = "AI_REQUEST"
    AI_RESPONSE_VALIDATION = "AI_RESPONSE_VALIDATION"
    SCORING = "SCORING"
    PERSISTENCE = "PERSISTENCE"
    FINALIZATION = "FINALIZATION"
    UNEXPECTED = "UNEXPECTED"
