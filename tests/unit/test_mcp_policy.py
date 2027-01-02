import asyncio

from unittest.mock import Mock

import pytest

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.mcp_integration.adapter import (
    build_mcp_tools,
)

from backend.app.mcp_integration.client import (
    ALL_HR_TOOLS,
    EMPLOYEE_TOOLS,
    POLICY_TOOLS,
    HRMCPClient,
    MCPClientError,
)

from backend.app.schemas.ai import AgentType

from backend.app.schemas.policy import (
    PolicySearchResponse,
)

from backend.app.services.policy_retrieval_service import (
    policy_retrieval_service,
)


def test_policy_tool_discovery():

    tools = build_mcp_tools(
        principal=Mock(),

        agent_type=AgentType.HR_POLICY,
    )

    assert len(tools) == 1

    assert (
        tools[0].name
        == "search_hr_policies"
    )

    assert POLICY_TOOLS == frozenset({
        "search_hr_policies",
    })

    assert len(ALL_HR_TOOLS) == 20


def test_policy_mcp_uses_trusted_principal(
    monkeypatch,
):

    principal = Mock()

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

    tools = build_mcp_tools(
        principal=principal,

        agent_type=AgentType.HR_POLICY,
    )

    result = tools[0].invoke({
        "filters": {
            "query": "Work-from-home policy",

            "top_k": 5,
        }
    })

    assert result == {
        "matches": [],

        "match_count": 0,
    }

    mocked_search.assert_called_once()

    arguments = (
        mocked_search.call_args.kwargs
    )

    assert (
        arguments["principal"]
        is principal
    )

    assert (
        arguments["filters"].query
        == "Work-from-home policy"
    )

    assert (
        arguments["filters"].top_k
        == 5
    )


def test_policy_mcp_preserves_access_denial(
    monkeypatch,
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

    tools = build_mcp_tools(
        principal=Mock(),

        agent_type=AgentType.HR_POLICY,
    )

    with pytest.raises(
        AuthorizationDenied
    ):

        tools[0].invoke({
            "filters": {
                "query": "Restricted HR policies",

                "top_k": 5,
            }
        })

    mocked_search.assert_called_once()


def test_policy_mcp_rejects_invalid_arguments(
    monkeypatch,
):

    mocked_search = Mock()

    monkeypatch.setattr(
        policy_retrieval_service,

        "search",

        mocked_search,
    )

    tools = build_mcp_tools(
        principal=Mock(),

        agent_type=AgentType.HR_POLICY,
    )

    with pytest.raises(ValueError):

        tools[0].invoke({
            "filters": {
                "query": "Leave policy",

                "top_k": 100,
            }
        })

    mocked_search.assert_not_called()


def test_policy_tool_blocked_by_employee_allowlist():

    client = HRMCPClient(
        principal=Mock(),

        allowed_tools=EMPLOYEE_TOOLS,
    )

    with pytest.raises(MCPClientError):

        asyncio.run(
            client.call_tool(
                tool_name="search_hr_policies",

                arguments={
                    "filters": {
                        "query": "HR policies",

                        "top_k": 5,
                    }
                },
            )
        )