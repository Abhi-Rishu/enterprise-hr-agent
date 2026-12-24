
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from backend.app.core.config import settings


class LLMConfigurationError(RuntimeError):
    """Raised when LLM configuration is invalid."""


@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:
    """Return a cached Gemini LLM client."""

    if (
        settings.google_api_key is None
        or not settings.google_api_key.get_secret_value()
    ):
        raise LLMConfigurationError(
            "Google API key is not configured."
        )

    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=(
            settings.google_api_key.get_secret_value()
        ),
        max_output_tokens=settings.gemini_max_output_tokens,
        timeout=settings.gemini_timeout,
        max_retries=settings.gemini_max_retries
    )
