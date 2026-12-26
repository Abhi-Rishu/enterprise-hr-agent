from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from langchain_core.messages import AIMessage

from pydantic import BaseModel

from backend.app.core.llm import LLMConfigurationError

from backend.app.core.llm_errors import (
    LLMErrorCategory,
    classify_llm_error,
)

from backend.app.services.llm_service import (
    LLMService,
    LLMServiceError,
)


class FakeProviderError(RuntimeError):

    def __init__(
        self,
        code=None,
        status=None,
        message="Provider request failed",
    ):

        super().__init__(message)

        self.code = code

        self.status = status


class SampleSchema(BaseModel):

    value: int


@pytest.mark.parametrize(
    "code,category,potentially_retryable",
    [
        (400, LLMErrorCategory.INVALID_REQUEST, False),
        (401, LLMErrorCategory.AUTHENTICATION, False),
        (403, LLMErrorCategory.PERMISSION_DENIED, False),
        (404, LLMErrorCategory.NOT_FOUND, False),
        (408, LLMErrorCategory.TIMEOUT, True),
        (429, LLMErrorCategory.RATE_LIMIT, True),
        (500, LLMErrorCategory.UNAVAILABLE, True),
        (502, LLMErrorCategory.UNAVAILABLE, True),
        (503, LLMErrorCategory.UNAVAILABLE, True),
        (504, LLMErrorCategory.TIMEOUT, True),
    ],
)
def test_http_error_classification(
    code,
    category,
    potentially_retryable,
):

    error = FakeProviderError(code=code)

    failure = classify_llm_error(error)

    assert failure.category == category

    assert failure.status_code == code

    assert (
        failure.potentially_retryable
        == potentially_retryable
    )


def test_wrapped_rate_limit_error():

    inner = FakeProviderError(
        code=429,
        status="RESOURCE_EXHAUSTED",
    )

    outer = RuntimeError("Wrapped provider error")

    outer.__cause__ = inner

    failure = classify_llm_error(outer)

    assert failure.category == LLMErrorCategory.RATE_LIMIT

    assert failure.status_code == 429

    assert failure.provider_status == "RESOURCE_EXHAUSTED"


def test_provider_status_without_http_code():

    error = FakeProviderError(
        status="UNAVAILABLE"
    )

    failure = classify_llm_error(error)

    assert failure.category == LLMErrorCategory.UNAVAILABLE

    assert failure.potentially_retryable is True


def test_response_status_code():

    error = RuntimeError("HTTP request failed")

    error.response = SimpleNamespace(
        status_code=503
    )

    failure = classify_llm_error(error)

    assert failure.status_code == 503

    assert failure.category == LLMErrorCategory.UNAVAILABLE


def test_configuration_error():

    error = LLMConfigurationError(
        "Missing configuration"
    )

    failure = classify_llm_error(error)

    assert failure.category == LLMErrorCategory.CONFIGURATION

    assert failure.potentially_retryable is False


@pytest.mark.parametrize(
    "error,category",
    [
        (
            TimeoutError("Request timed out"),
            LLMErrorCategory.TIMEOUT,
        ),
        (
            ConnectionError("Connection failed"),
            LLMErrorCategory.CONNECTION,
        ),
    ],
)
def test_transport_errors(error, category):

    failure = classify_llm_error(error)

    assert failure.category == category

    assert failure.potentially_retryable is True


def test_unknown_error_not_retryable():

    failure = classify_llm_error(
        RuntimeError("Unexpected failure")
    )

    assert failure.category == LLMErrorCategory.UNKNOWN

    assert failure.potentially_retryable is False


def test_exception_chain_cycle():

    error = RuntimeError("Cyclic exception")

    error.__cause__ = error

    failure = classify_llm_error(error)

    assert failure.category == LLMErrorCategory.UNKNOWN


def test_generate_preserves_failure_metadata(caplog):

    llm = Mock()

    llm.invoke.side_effect = FakeProviderError(
        code=429,
        status="RESOURCE_EXHAUSTED",
        message="sensitive-provider-error-data",
    )

    with patch(
        "backend.app.services.llm_service.get_llm",
        return_value=llm,
    ):

        with pytest.raises(LLMServiceError) as exc_info:

            LLMService().generate(
                system_prompt="System",
                user_prompt="User",
            )

    failure = exc_info.value.failure

    assert failure.category == LLMErrorCategory.RATE_LIMIT

    assert failure.status_code == 429

    assert "sensitive-provider-error-data" not in caplog.text

    assert (
        "sensitive-provider-error-data"
        not in str(exc_info.value)
    )

    llm.invoke.assert_called_once()


def test_structured_generation_failure():

    llm = Mock()

    structured_llm = Mock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.side_effect = FakeProviderError(
        code=503,
        status="UNAVAILABLE",
    )

    with patch(
        "backend.app.services.llm_service.get_llm",
        return_value=llm,
    ):

        with pytest.raises(LLMServiceError) as exc_info:

            LLMService().generate_structured(
                system_prompt="System",
                user_prompt="User",
                schema=SampleSchema,
            )

    assert (
        exc_info.value.failure.category
        == LLMErrorCategory.UNAVAILABLE
    )

    structured_llm.invoke.assert_called_once()


def test_invalid_structured_response():

    llm = Mock()

    structured_llm = Mock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = {
        "value": "not-an-integer"
    }

    with patch(
        "backend.app.services.llm_service.get_llm",
        return_value=llm,
    ):

        with pytest.raises(LLMServiceError) as exc_info:

            LLMService().generate_structured(
                system_prompt="System",
                user_prompt="User",
                schema=SampleSchema,
            )

    assert (
        exc_info.value.failure.category
        == LLMErrorCategory.INVALID_RESPONSE
    )

    assert (
        exc_info.value.failure.potentially_retryable
        is False
    )


def test_empty_response_classification():

    llm = Mock()

    llm.invoke.return_value = AIMessage(
        content=""
    )

    with patch(
        "backend.app.services.llm_service.get_llm",
        return_value=llm,
    ):

        with pytest.raises(LLMServiceError) as exc_info:

            LLMService().generate(
                system_prompt="System",
                user_prompt="User",
            )

    assert (
        exc_info.value.failure.category
        == LLMErrorCategory.INVALID_RESPONSE
    )