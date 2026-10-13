"""GEP / OpenAI-compatible LLM Provider Adapter.

Provides an enterprise-ready adapter for interacting with a corporate GEP gateway
or any OpenAI-compatible inference endpoint without leaking credentials or candidate PII.
"""

from typing import Optional

from ai.config import AISettings, get_ai_settings
from ai.exceptions import (
    AIConfigurationError,
    EmptyLLMResponseError,
    LLMProviderError,
    LLMTimeoutError,
)
from ai.providers.base import LLMProvider, LLMProviderResponse


class GEPLLMProvider(LLMProvider):
    """Adapter for GEP or OpenAI-compatible LLM endpoints.

    NOTE: Mock mode remains the default until corporate GEP gateway credentials,
    endpoint formats, and authentication certificates are officially verified.
    """

    def __init__(self, settings: Optional[AISettings] = None) -> None:
        self.settings = settings or get_ai_settings()
        self._provider_name = "gep"
        self._model_name = self.settings.llm_model
        self._client = None

    @property
    def provider_name(self) -> str:
        return self._provider_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def validate_configuration(self) -> None:
        """Validate configuration settings without making network calls."""
        api_key = self.settings.llm_api_key
        if not api_key or not api_key.strip():
            raise AIConfigurationError(
                "LLM_API_KEY is not configured. Please supply a valid API key in environment or .env file."
            )
        if not self.settings.llm_model or not self.settings.llm_model.strip():
            raise AIConfigurationError(
                "LLM_MODEL is not configured. Please specify a model identifier."
            )

    def _get_client(self):
        """Instantiate OpenAI client configured for GEP/OpenAI-compatible endpoint."""
        if self._client is not None:
            return self._client

        self.validate_configuration()
        api_key = self.settings.llm_api_key

        try:
            from openai import OpenAI

            kwargs = {
                "api_key": api_key,
                "timeout": self.settings.llm_timeout_seconds,
            }
            if self.settings.llm_base_url:
                kwargs["base_url"] = self.settings.llm_base_url

            self._client = OpenAI(**kwargs)
            return self._client
        except Exception as exc:
            raise AIConfigurationError(
                "Failed to initialize OpenAI/GEP client library", cause=exc
            ) from exc

    def generate(self, system_prompt: str, user_prompt: str) -> LLMProviderResponse:
        """Call the GEP or OpenAI-compatible chat completion endpoint.

        Ensures that prompt contents and candidate data are never exposed in exception traces.
        """
        client = self._get_client()

        try:
            import openai

            response = client.chat.completions.create(
                model=self._model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self.settings.llm_temperature,
                max_tokens=self.settings.llm_max_output_tokens,
                response_format={"type": "json_object"},
            )

            if not response.choices:
                raise EmptyLLMResponseError("LLM provider returned empty choices list")

            first_choice = response.choices[0]
            content = first_choice.message.content

            if not content or not content.strip():
                raise EmptyLLMResponseError("LLM provider returned null or empty message content")

            return LLMProviderResponse(
                content=content,
                provider_name=self.provider_name,
                model_name=self.model_name,
            )

        except openai.APITimeoutError as timeout_err:
            raise LLMTimeoutError(
                f"LLM request timed out after {self.settings.llm_timeout_seconds}s",
                cause=timeout_err,
            ) from timeout_err
        except openai.AuthenticationError as auth_err:
            raise AIConfigurationError(
                "LLM provider authentication failed. Check LLM_API_KEY configuration.",
                cause=auth_err,
            ) from auth_err
        except openai.APIConnectionError as conn_err:
            raise LLMProviderError(
                "Unable to establish connection to LLM endpoint",
                cause=conn_err,
            ) from conn_err
        except openai.APIError as api_err:
            raise LLMProviderError(
                f"LLM provider returned an API error: {api_err.message or 'Unknown error'}",
                cause=api_err,
            ) from api_err
        except Exception as generic_err:
            if isinstance(
                generic_err,
                (AIConfigurationError, LLMTimeoutError, EmptyLLMResponseError, LLMProviderError),
            ):
                raise
            raise LLMProviderError(
                "Unexpected failure communicating with LLM provider",
                cause=generic_err,
            ) from generic_err
