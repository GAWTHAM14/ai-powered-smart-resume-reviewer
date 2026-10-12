"""Domain enumerations for the AI analysis layer."""

from enum import Enum


class FitCategory(str, Enum):
    """Business fit category based on deterministic score thresholds."""

    GOOD_MATCH = "Good Match"
    AVERAGE_MATCH = "Average Match"
    POOR_MATCH = "Poor Match"


class AnalysisStatus(str, Enum):
    """Status indicator for resume analysis."""

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ProviderType(str, Enum):
    """Supported LLM provider backend types."""

    MOCK = "mock"
    GEP = "gep"


class MockScenario(str, Enum):
    """Deterministic simulation scenarios supported by MockLLMProvider."""

    GOOD_MATCH = "mock-good"
    AVERAGE_MATCH = "mock-average"
    POOR_MATCH = "mock-poor"
    MALFORMED = "mock-malformed"
    EMPTY_REQUIRED_SKILLS = "mock-empty-skills"
