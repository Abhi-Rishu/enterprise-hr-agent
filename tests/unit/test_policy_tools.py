from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pydantic import ValidationError

from backend.app.agents.tools.policy_tools import (
    build_policy_tools,
)

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.schemas.policy import (
    PolicySearchResponse,
)

from backend.app.services.policy_retrieval_service import (
    policy_retrieval_service,
)


@pytest.fixture
def context():

    return SimpleNamespace(
        db=Mock(),

        principal=Mock(),
    )


@pytest.fixture
def policy_tool(context):

    tools = build_policy_tools(
        context
    )

    assert len(tools) == 1

    return tools[0]


def test_policy_tool_uses_trusted_context(
    monkeypatch,
    context,
    policy_tool,
):

    mocked_search = Mock(

        return_value=PolicySearchResponse(
            matches=[],

            match_count=0,
        )
    )

    monkeypatch.setattr(
        policy_retrieval_service,

        "search",

        mocked_search,
    )

    result = policy_tool.invoke({
        "query": "Work-from-home policy",

        "top_k": 5,
    })

    assert result == {
        "matches": [],
        "match_count": 0,
    }

    mocked_search.assert_called_once()

    arguments = (
        mocked_search.call_args.kwargs
    )

    assert arguments["db"] is context.db

    assert (
        arguments["principal"]
        is context.principal
    )

    assert (
        arguments["filters"].query
        == "Work-from-home policy"
    )

    assert (
        arguments["filters"].top_k
        == 5
    )


def test_policy_tool_preserves_access_denial(
    monkeypatch,
    policy_tool,
):

    mocked_search = Mock(
        side_effect=AuthorizationDenied(
            "Access denied."
        )
    )

    monkeypatch.setattr(
        policy_retrieval_service,

        "search",

        mocked_search,
    )

    with pytest.raises(
        AuthorizationDenied
    ):

        policy_tool.invoke({
            "query": "Restricted HR policy",

            "top_k": 5,
        })


def test_policy_tool_rejects_invalid_top_k(
    monkeypatch,
    policy_tool,
):

    mocked_search = Mock()

    monkeypatch.setattr(
        policy_retrieval_service,

        "search",

        mocked_search,
    )

    with pytest.raises(ValidationError):

        policy_tool.invoke({
            "query": "Leave policy",

            "top_k": 11,
        })

    mocked_search.assert_not_called()