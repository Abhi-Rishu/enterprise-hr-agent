
from unittest.mock import MagicMock, patch

import pytest

from langchain_core.messages import AIMessage

from backend.app.schemas.ai import (
    AgentType,
    IntentClassification
)

from backend.app.services.llm_service import (
    LLMService,
    LLMServiceError
)


@pytest.fixture
def service():
    return LLMService()


def test_extract_plain_text(service):

    message = AIMessage(
        content="Hello WorkforceIQ"
    )

    assert service.extract_text(message) == (
        "Hello WorkforceIQ"
    )


def test_extract_structured_text(service):

    message = AIMessage(
        content=[
            {
                "type": "text",
                "text": "Hello WorkforceIQ"
            }
        ]
    )

    assert service.extract_text(message) == (
        "Hello WorkforceIQ"
    )


def test_extract_multiple_text_blocks(service):

    message = AIMessage(
        content=[
            {"type": "text", "text": "First"},
            {"type": "text", "text": "Second"}
        ]
    )

    assert service.extract_text(message) == (
        "First\nSecond"
    )


def test_extract_empty_content(service):

    message = AIMessage(content=[])

    assert service.extract_text(message) == ""


@patch("backend.app.services.llm_service.get_llm")
def test_generate_success(mock_get_llm, service):

    mock_llm = MagicMock()

    mock_llm.invoke.return_value = AIMessage(
        content="HR response",
        usage_metadata={
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15
        }
    )

    mock_get_llm.return_value = mock_llm

    result = service.generate(
        "System prompt",
        "User prompt"
    )

    assert result.content == "HR response"
    assert result.usage.input_tokens == 10
    assert result.usage.output_tokens == 5
    assert result.usage.total_tokens == 15


@patch("backend.app.services.llm_service.get_llm")
def test_generate_failure(mock_get_llm, service):

    mock_llm = MagicMock()

    mock_llm.invoke.side_effect = RuntimeError(
        "API unavailable"
    )

    mock_get_llm.return_value = mock_llm

    with pytest.raises(
        LLMServiceError,
        match="Unable to generate an AI response"
    ):
        service.generate(
            "System prompt",
            "User prompt"
        )


@patch("backend.app.services.llm_service.get_llm")
def test_generate_empty_response(
    mock_get_llm,
    service
):

    mock_llm = MagicMock()

    mock_llm.invoke.return_value = AIMessage(
        content=""
    )

    mock_get_llm.return_value = mock_llm

    with pytest.raises(
        LLMServiceError,
        match="The model returned no text response"
    ):
        service.generate(
            "System prompt",
            "User prompt"
        )


@patch("backend.app.services.llm_service.get_llm")
def test_generate_structured_success(
    mock_get_llm,
    service
):

    mock_llm = MagicMock()

    mock_structured = MagicMock()

    mock_structured.invoke.return_value = (
        IntentClassification(
            agent=AgentType.ATTENDANCE,
            intent="Retrieve absence count",
            confidence=0.98
        )
    )

    mock_llm.with_structured_output.return_value = (
        mock_structured
    )

    mock_get_llm.return_value = mock_llm

    result = service.generate_structured(
        "Classify intent",
        "Who is absent today?",
        IntentClassification
    )

    assert isinstance(
        result,
        IntentClassification
    )

    assert result.agent == AgentType.ATTENDANCE
    assert result.confidence == 0.98


@patch("backend.app.services.llm_service.get_llm")
def test_generate_structured_invalid_output(
    mock_get_llm,
    service
):

    mock_llm = MagicMock()

    mock_structured = MagicMock()

    mock_structured.invoke.return_value = {
        "agent": "invalid_agent",
        "confidence": 2.0
    }

    mock_llm.with_structured_output.return_value = (
        mock_structured
    )

    mock_get_llm.return_value = mock_llm

    with pytest.raises(LLMServiceError):

        service.generate_structured(
            "Classify intent",
            "Invalid request",
            IntentClassification
        )


@patch("backend.app.services.llm_service.get_llm")
def test_generate_structured_failure(
    mock_get_llm,
    service
):

    mock_llm = MagicMock()

    mock_llm.with_structured_output.side_effect = (
        RuntimeError("API error")
    )

    mock_get_llm.return_value = mock_llm

    with pytest.raises(
        LLMServiceError,
        match="Unable to generate a structured AI response"
    ):

        service.generate_structured(
            "Classify intent",
            "User request",
            IntentClassification
        )
