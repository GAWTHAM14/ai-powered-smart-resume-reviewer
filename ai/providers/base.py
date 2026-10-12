"""Base abstraction for LLM providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMProviderResponse:
    """Standardized response container returned by all LLM providers."""

    content: str
    provider_name: str
    model_name: str


class LLMProvider(ABC):
    """Abstract interface defining the contract for all LLM providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider backend."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the model."""
        pass

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> LLMProviderResponse:
        """Execute text generation against the model.

        Args:
            system_prompt: System instructions and JSON schema constraints.
            user_prompt: User message containing delimited JD and resume.

        Returns:
            LLMProviderResponse containing raw text content and metadata.

        Raises:
            LLMProviderError: On communication or provider failure.
            LLMTimeoutError: When generation exceeds timeout threshold.
            EmptyLLMResponseError: When empty content is received.
        """
        pass
