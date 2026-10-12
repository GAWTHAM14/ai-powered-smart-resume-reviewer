"""Domain-specific exceptions for the AI-analysis layer.

All exceptions expose user-safe messages, prevent confidential/PII data leakage,
and preserve underlying root causes for diagnostics.
"""

from typing import Optional


class AIError(Exception):
    """Base exception for all AI layer errors."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause
        if cause is not None and self.__cause__ is None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


class AIConfigurationError(AIError):
    """Raised when environment or provider configuration is missing or invalid."""


class PromptBuildError(AIError):
    """Raised when prompt construction or document sanitization fails."""


class LLMProviderError(AIError):
    """Raised when an external LLM provider call fails."""


class LLMTimeoutError(LLMProviderError):
    """Raised when an LLM request exceeds the configured timeout threshold."""


class EmptyLLMResponseError(LLMProviderError):
    """Raised when the LLM provider returns an empty or whitespace-only response."""


class InvalidLLMResponseError(AIError):
    """Raised when the raw LLM output cannot be parsed into valid JSON."""


class ResponseValidationError(AIError):
    """Raised when the structured LLM output fails schema or domain constraints."""


class ScoringError(AIError):
    """Raised when deterministic skill scoring or fit derivation encounters an anomaly."""
