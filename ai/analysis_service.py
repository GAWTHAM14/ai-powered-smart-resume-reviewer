"""Analysis Orchestration Service.

Coordinates prompt assembly, LLM provider invocation, structured response parsing,
deterministic skill scoring, and final contract validation.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Optional

from ai.config import AISettings, get_ai_settings
from ai.enums import AnalysisStatus, ProviderType
from ai.exceptions import AIConfigurationError, AIError
from ai.models import ResumeAnalysisRequest, ResumeAnalysisResult
from ai.prompt_builder import PromptBuilder
from ai.providers.base import LLMProvider
from ai.providers.gep_provider import GEPLLMProvider
from ai.providers.mock_provider import MockLLMProvider
from ai.response_parser import ResponseParser
from ai.scoring import ScoringEngine, deduplicate_preserving_order

logger = logging.getLogger(__name__)


class ResumeAnalysisService:
    """Orchestrates end-to-end AI analysis for a single candidate resume against a JD.

    This service is stateless and persistence-agnostic.
    """

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        settings: Optional[AISettings] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        response_parser: Optional[ResponseParser] = None,
        scoring_engine: Optional[ScoringEngine] = None,
    ) -> None:
        self.settings = settings or get_ai_settings()
        if provider is not None:
            self.provider = provider
        else:
            provider_type = self.settings.llm_provider.lower().strip()
            if provider_type == ProviderType.GEP.value:
                self.provider = GEPLLMProvider(settings=self.settings)
            elif provider_type == ProviderType.MOCK.value:
                self.provider = MockLLMProvider(
                    scenario=self.settings.mock_scenario,
                    model_name=self.settings.llm_model,
                )
            else:
                raise AIConfigurationError(
                    f"Unsupported LLM_PROVIDER: '{self.settings.llm_provider}'. Supported providers: 'mock', 'gep'."
                )
        self.prompt_builder = prompt_builder or PromptBuilder(self.settings)
        self.response_parser = response_parser or ResponseParser()
        self.scoring_engine = scoring_engine or ScoringEngine(self.settings)

    def analyze(self, request: ResumeAnalysisRequest) -> ResumeAnalysisResult:
        """Execute end-to-end resume evaluation for the given request.

        Args:
            request: Validated ResumeAnalysisRequest containing JD and resume text.

        Returns:
            Validated ResumeAnalysisResult containing deterministic scores and metadata.

        Raises:
            AIError subclass on validation, provider, parsing, or scoring failure.
        """
        start_time = time.perf_counter()

        logger.info(
            "Starting resume analysis. analysis_id=%s job_id=%s resume_id=%s file_name=%s provider=%s model=%s prompt_version=%s",
            request.analysis_id,
            request.job_id,
            request.resume_id,
            request.file_name,
            self.provider.provider_name,
            self.provider.model_name,
            self.prompt_builder.version,
        )

        try:
            # 1. Build sanitized, delimited prompts
            system_prompt, user_prompt = self.prompt_builder.build_prompts(
                job_description=request.job_description,
                resume_text=request.resume_text,
                technical_question_count=request.technical_question_count,
                behavioural_question_count=request.behavioural_question_count,
            )

            # 2. Invoke LLM provider
            provider_response = self.provider.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )

            # 3. Parse and validate structured output
            raw_parsed = self.response_parser.parse_raw_response(
                raw_content=provider_response.content,
                expected_technical_count=request.technical_question_count,
                expected_behavioural_count=request.behavioural_question_count,
            )

            # 4. Normalize and deduplicate skills
            cleaned_required = deduplicate_preserving_order(raw_parsed.required_skills)
            cleaned_matching = deduplicate_preserving_order(raw_parsed.matching_skills)
            cleaned_missing = deduplicate_preserving_order(raw_parsed.missing_skills)

            # 5. Deterministic scoring and fit category derivation
            calculated_score, score_warning = self.scoring_engine.calculate_match_percentage(
                required_skills=cleaned_required,
                matching_skills=cleaned_matching,
                llm_semantic_percentage=raw_parsed.llm_skill_match_percentage,
            )

            fit_category = self.scoring_engine.derive_fit_category(calculated_score)

            # 6. Aggregate warnings
            final_warnings = list(raw_parsed.warnings)
            if score_warning:
                final_warnings.append(score_warning)

            # 7. Construct final validated result contract
            duration_sec = time.perf_counter() - start_time
            logger.info(
                "Completed resume analysis successfully. analysis_id=%s score=%d fit_category=%s duration=%.2fs",
                request.analysis_id,
                calculated_score,
                fit_category.value,
                duration_sec,
            )

            return ResumeAnalysisResult(
                analysis_id=request.analysis_id,
                job_id=request.job_id,
                resume_id=request.resume_id,
                file_name=request.file_name,
                status=AnalysisStatus.COMPLETED,
                required_skills=cleaned_required,
                matching_skills=cleaned_matching,
                missing_skills=cleaned_missing,
                strengths=raw_parsed.strengths,
                improvement_areas=raw_parsed.improvement_areas,
                calculated_skill_match_percentage=calculated_score,
                llm_skill_match_percentage=raw_parsed.llm_skill_match_percentage,
                fit_category=fit_category,
                justification=raw_parsed.justification,
                technical_questions=raw_parsed.technical_questions,
                behavioural_questions=raw_parsed.behavioural_questions,
                warnings=final_warnings,
                provider_name=provider_response.provider_name,
                model_name=provider_response.model_name,
                prompt_version=self.prompt_builder.version,
                completed_at=datetime.now(timezone.utc).isoformat(),
            )

        except Exception as exc:
            duration_sec = time.perf_counter() - start_time
            logger.error(
                "Resume analysis failed. analysis_id=%s error_type=%s duration=%.2fs",
                request.analysis_id,
                type(exc).__name__,
                duration_sec,
            )
            if isinstance(exc, AIError):
                raise
            raise AIError(f"Unexpected error during resume analysis: {str(exc)}", cause=exc) from exc
