"""Centralized configuration for the AI layer using pydantic-settings."""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from ai.enums import ProviderType


class AISettings(BaseSettings):
    """Application settings and thresholds for the AI analysis layer."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Provider & Model Settings
    llm_provider: str = Field(
        default=ProviderType.MOCK.value,
        description="Active LLM provider backend ('mock' or 'gep')",
    )
    llm_api_key: Optional[str] = Field(
        default=None,
        description="API Key for GEP or OpenAI-compatible endpoint",
    )
    llm_base_url: Optional[str] = Field(
        default=None,
        description="Base URL for GEP or OpenAI-compatible endpoint",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="Target model identifier",
    )
    llm_timeout_seconds: float = Field(
        default=30.0,
        description="HTTP request timeout in seconds",
        ge=1.0,
        le=300.0,
    )
    llm_max_output_tokens: int = Field(
        default=2500,
        description="Maximum tokens generated in response",
        ge=256,
        le=8192,
    )
    llm_temperature: float = Field(
        default=0.1,
        description="Sampling temperature for deterministic structured outputs",
        ge=0.0,
        le=1.0,
    )

    # Deterministic Scoring Thresholds
    good_match_threshold: int = Field(
        default=75,
        description="Inclusive lower bound for 'Good Match' category",
        ge=0,
        le=100,
    )
    average_match_threshold: int = Field(
        default=50,
        description="Inclusive lower bound for 'Average Match' category",
        ge=0,
        le=100,
    )

    # Question Count Requirements
    default_technical_question_count: int = Field(
        default=5,
        description="Required number of technical interview questions",
        ge=1,
        le=10,
    )
    default_behavioural_question_count: int = Field(
        default=2,
        description="Required number of behavioural interview questions",
        ge=1,
        le=5,
    )

    # Text Input Constraints
    min_job_description_length: int = Field(
        default=50,
        description="Minimum character length for job description",
        ge=10,
    )
    min_resume_text_length: int = Field(
        default=100,
        description="Minimum character length for extracted resume text",
        ge=20,
    )
    max_input_length: int = Field(
        default=30000,
        description="Maximum permitted character length for text inputs to prevent prompt overflow",
        ge=1000,
    )

    # Prompt Engineering Metadata
    prompt_version: str = Field(
        default="resume-analysis-v1",
        description="Centrally tracked prompt template version",
    )

    # Mock Scenario Override
    mock_scenario: str = Field(
        default="mock-average",
        description="Default deterministic scenario for MockLLMProvider",
    )


@lru_cache(maxsize=1)
def get_ai_settings() -> AISettings:
    """Return cached instance of AISettings loaded from environment."""
    return AISettings()
