import pytest

from pydantic import ValidationError

from backend.app.schemas.chat import (
    ChatRequest,
)


def test_valid_chat_request():

    request = ChatRequest(
        message="Show my employee profile."
    )

    assert (
        request.message
        == "Show my employee profile."
    )


def test_chat_message_whitespace_removed():

    request = ChatRequest(
        message="  Show my payroll.  "
    )

    assert request.message == "Show my payroll."


@pytest.mark.parametrize(
    "message",
    [
        "",
        "   ",
        "x" * 4001,
        123,
        None,
        ["Show my profile"],
    ],
)
def test_invalid_chat_messages(message):

    with pytest.raises(ValidationError):

        ChatRequest(
            message=message
        )


@pytest.mark.parametrize(
    "extra_fields",
    [
        {"role": "admin"},
        {"employee_id": 37},
        {"permissions": ["payroll:read:all"]},
    ],
)
def test_chat_rejects_identity_overrides(
    extra_fields,
):

    with pytest.raises(ValidationError):

        ChatRequest(
            message="Show employee payroll.",
            **extra_fields,
        )