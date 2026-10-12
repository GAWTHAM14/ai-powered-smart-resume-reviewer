"""Domain-specific exceptions for the application-service and batch-orchestration layer.

All exceptions expose user-safe messages, prevent sensitive data leakage,
and preserve root causes for diagnostics.
"""

from typing import Optional


class BatchOrchestrationError(Exception):
    """Base exception for all batch and orchestration service errors."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause
        if cause is not None and self.__cause__ is None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


class BatchSizeError(BatchOrchestrationError, ValueError):
    """Raised when the number of resume documents is outside the allowed bounds (1 to 5)."""


class JobNotFoundError(BatchOrchestrationError):
    """Raised when a job identifier does not exist in the database."""


class JobNotProcessableError(BatchOrchestrationError):
    """Raised when a job is in a non-processable state (e.g. PROCESSING, COMPLETED, FAILED)."""


class BatchInitializationError(BatchOrchestrationError):
    """Raised when Phase 1 batch initialization or resume metadata creation fails."""


class BatchFinalizationError(BatchOrchestrationError):
    """Raised when Phase 3 final status resolution or job status update fails."""


class PersistenceOperationError(BatchOrchestrationError):
    """Raised when database operations encounter fatal or unrecoverable persistence errors."""
