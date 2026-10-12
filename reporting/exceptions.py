"""Domain-specific exceptions for the PDF reporting layer.

All exceptions expose user-safe messages, prevent sensitive data or stack trace
leakage, and preserve underlying root causes for diagnostics.
"""

from typing import Optional


class ReportingError(Exception):
    """Base exception for all reporting layer errors."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause
        if cause is not None and self.__cause__ is None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


class ReportJobNotFoundError(ReportingError):
    """Raised when the specified Job ID does not exist in SQLite."""


class ReportNotEligibleError(ReportingError):
    """Raised when a job is in an ineligible status (e.g. CREATED, PROCESSING, FAILED, ARCHIVED)."""


class NoSuccessfulAnalysesError(ReportNotEligibleError):
    """Raised when a job contains zero completed candidate analyses to report."""


class ReportDataError(ReportingError):
    """Raised when persisted reporting data is invalid or incomplete."""


class PDFGenerationError(ReportingError):
    """Raised when ReportLab layout assembly or PDF byte rendering fails."""
