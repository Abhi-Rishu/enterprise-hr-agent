
import logging
from typing import TypeVar

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage
)
from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.core.llm import get_llm
from backend.app.schemas.ai import (
    LLMResponse,
    TokenUsage
)


logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMServiceError(RuntimeError):
    """Raised when an LLM operation fails."""


class LLMService:

    @staticmethod
    def extract_text(message: AIMessage) -> str:
        """Normalize string and structured text responses."""

        content = message.content

        if isinstance(content, str):
            return content.strip()

        if isinstance(content, list):

            text_parts = []

            for block in content:

                if isinstance(block, str):
                    text_parts.append(block)

                elif isinstance(block, dict):

                    if block.get("type") == "text":
                        text = block.get("text", "")

                        if isinstance(text, str):
                            text_parts.append(text)

            return "\n".join(text_parts).strip()

        return ""

    def generate(
        self,
        system_prompt: str,
        user_prompt: str
    ) -> LLMResponse:
        """Generate a normalized LLM response."""

        try:

            llm = get_llm()

            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ])

            content = self.extract_text(response)

            if not content:
                raise LLMServiceError(
                    "The model returned no text response."
                )

            usage = response.usage_metadata or {}

            return LLMResponse(
                content=content,
                model=settings.gemini_model,
                usage=TokenUsage(
                    input_tokens=usage.get(
                        "input_tokens", 0
                    ),
                    output_tokens=usage.get(
                        "output_tokens", 0
                    ),
                    total_tokens=usage.get(
                        "total_tokens", 0
                    )
                )
            )

        except LLMServiceError:
            raise

        except Exception as exc:

            logger.error(
                "LLM generation failed: %s",
                type(exc).__name__
            )

            raise LLMServiceError(
                "Unable to generate an AI response."
            ) from exc

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T]
    ) -> T:
        """Generate and validate a structured LLM response."""

        try:

            llm = get_llm()

            structured_llm = llm.with_structured_output(
                schema
            )

            response = structured_llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ])

            if isinstance(response, schema):
                return response

            return schema.model_validate(response)

        except Exception as exc:

            logger.error(
                "Structured LLM generation failed: %s",
                type(exc).__name__
            )

            raise LLMServiceError(
                "Unable to generate a structured AI response."
            ) from exc


llm_service = LLMService()
