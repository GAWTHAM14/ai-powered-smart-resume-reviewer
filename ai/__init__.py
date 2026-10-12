"""AI-Analysis Layer for AI-Powered Smart Resume Reviewer.

This package provides prompt construction, LLM provider abstraction,
structured response parsing, deterministic skill scoring, and analysis orchestration.
"""

from ai.analysis_service import ResumeAnalysisService
from ai.config import AISettings, get_ai_settings
from ai.enums import AnalysisStatus, FitCategory, ProviderType
from ai.models import ResumeAnalysisRequest, ResumeAnalysisResult

__all__ = [
    "AISettings",
    "AnalysisStatus",
    "FitCategory",
    "ProviderType",
    "ResumeAnalysisRequest",
    "ResumeAnalysisResult",
    "ResumeAnalysisService",
    "get_ai_settings",
]
