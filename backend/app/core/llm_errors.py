from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from backend.app.core.llm import LLMConfigurationError


class LLMErrorCategory(StrEnum):

    RATE_LIMIT = "rate_limit"
    AUTHENTICATION = "authentication"
    PERMISSION_DENIED = "permission_denied"
    INVALID_REQUEST = "invalid_request"
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    CONNECTION = "connection"
    CONFIGURATION = "configuration"
    INVALID_RESPONSE = "invalid_response"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class LLMFailure:

    category: LLMErrorCategory

    status_code: int | None = None

    provider_status: str | None = None

    @property
    def potentially_retryable(self) -> bool:

        return self.category in {
            LLMErrorCategory.RATE_LIMIT,
            LLMErrorCategory.TIMEOUT,
            LLMErrorCategory.UNAVAILABLE,
            LLMErrorCategory.CONNECTION,
        }


HTTP_ERROR_MAP = {
    400: LLMErrorCategory.INVALID_REQUEST,
    401: LLMErrorCategory.AUTHENTICATION,
    403: LLMErrorCategory.PERMISSION_DENIED,
    404: LLMErrorCategory.NOT_FOUND,
    408: LLMErrorCategory.TIMEOUT,
    429: LLMErrorCategory.RATE_LIMIT,
    500: LLMErrorCategory.UNAVAILABLE,
    502: LLMErrorCategory.UNAVAILABLE,
    503: LLMErrorCategory.UNAVAILABLE,
    504: LLMErrorCategory.TIMEOUT,
}


PROVIDER_STATUS_MAP = {
    "RESOURCE_EXHAUSTED": LLMErrorCategory.RATE_LIMIT,
    "UNAUTHENTICATED": LLMErrorCategory.AUTHENTICATION,
    "PERMISSION_DENIED": LLMErrorCategory.PERMISSION_DENIED,
    "INVALID_ARGUMENT": LLMErrorCategory.INVALID_REQUEST,
    "FAILED_PRECONDITION": LLMErrorCategory.INVALID_REQUEST,
    "NOT_FOUND": LLMErrorCategory.NOT_FOUND,
    "DEADLINE_EXCEEDED": LLMErrorCategory.TIMEOUT,
    "UNAVAILABLE": LLMErrorCategory.UNAVAILABLE,
    "INTERNAL": LLMErrorCategory.UNAVAILABLE,
}


def get_status_code(
    error: BaseException,
) -> int | None:

    response = getattr(error, "response", None)

    candidates = (
        getattr(error, "status_code", None),
        getattr(error, "code", None),
        getattr(response, "status_code", None),
    )

    return next(
        (
            int(value)
            for value in candidates
            if isinstance(value, int)
            and 100 <= value <= 599
        ),
        None,
    )


def get_provider_status(
    error: BaseException,
) -> str | None:

    status = getattr(error, "status", None)

    if (
        isinstance(status, str)
        and status in PROVIDER_STATUS_MAP
    ):
        return status

    return None


def classify_llm_error(
    exception: BaseException,
) -> LLMFailure:
    """Classify an LLM failure without exposing raw error data."""

    error: BaseException | None = exception

    visited: set[int] = set()

    fallback = LLMFailure(
        category=LLMErrorCategory.UNKNOWN
    )

    for _ in range(8):

        if error is None or id(error) in visited:
            break

        visited.add(id(error))

        status_code = get_status_code(error)

        provider_status = get_provider_status(error)

        if status_code in HTTP_ERROR_MAP:

            return LLMFailure(
                category=HTTP_ERROR_MAP[status_code],
                status_code=status_code,
                provider_status=provider_status,
            )

        if provider_status is not None:

            return LLMFailure(
                category=PROVIDER_STATUS_MAP[
                    provider_status
                ],
                status_code=status_code,
                provider_status=provider_status,
            )

        if (
            fallback.category
            == LLMErrorCategory.UNKNOWN
        ):

            if isinstance(
                error,
                LLMConfigurationError,
            ):

                fallback = LLMFailure(
                    category=LLMErrorCategory.CONFIGURATION
                )

            elif isinstance(error, ValidationError):

                fallback = LLMFailure(
                    category=LLMErrorCategory.INVALID_RESPONSE
                )

            elif isinstance(error, TimeoutError):

                fallback = LLMFailure(
                    category=LLMErrorCategory.TIMEOUT
                )

            elif isinstance(error, ConnectionError):

                fallback = LLMFailure(
                    category=LLMErrorCategory.CONNECTION
                )

            elif status_code is not None:

                fallback = LLMFailure(
                    category=LLMErrorCategory.UNKNOWN,
                    status_code=status_code,
                )

        error = (
            error.__cause__
            or error.__context__
        )

    return fallback