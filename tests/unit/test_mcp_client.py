import asyncio

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from backend.app.mcp_integration.client import (
    HRMCPClient,
    MCPClientError,
    MCPClientTimeout,
)

from backend.app.mcp_integration.schemas import (
    MCPErrorCode,
)


@pytest.fixture
def mcp_client():

    principal = Mock()

    connection = Mock()

    connection.list_tools = AsyncMock()

    connection.call_tool = AsyncMock()

    with patch(
        "backend.app.mcp_integration.client."
        "create_hr_mcp_server"
    ):

        with patch(
            "backend.app.mcp_integration.client.Client"
        ) as client_class:

            client_class.return_value.__aenter__ = (
                AsyncMock(
                    return_value=connection
                )
            )

            client_class.return_value.__aexit__ = (
                AsyncMock(
                    return_value=False
                )
            )

            service = HRMCPClient(
                principal=principal,
                allowed_tools=frozenset({
                    "get_my_profile"
                }),
            )

            yield service, connection


def test_discovery_filters_unapproved_tools(
    mcp_client,
):

    service, connection = mcp_client

    connection.list_tools.return_value = (
        SimpleNamespace(
            tools=[
                SimpleNamespace(
                    name="get_my_profile",
                    description="Employee profile",
                    input_schema={
                        "type": "object"
                    },
                ),
                SimpleNamespace(
                    name="get_my_payroll",
                    description="Payroll information",
                    input_schema={
                        "type": "object"
                    },
                ),
            ]
        )
    )

    tools = asyncio.run(
        service.list_tools()
    )

    assert len(tools) == 1

    assert tools[0].name == "get_my_profile"


def test_missing_required_tool(
    mcp_client,
):

    service, connection = mcp_client

    connection.list_tools.return_value = (
        SimpleNamespace(
            tools=[]
        )
    )

    with pytest.raises(
        MCPClientError,
        match="Required MCP tools are unavailable",
    ):

        asyncio.run(
            service.list_tools()
        )


def test_successful_mcp_tool_call(
    mcp_client,
):

    service, connection = mcp_client

    connection.call_tool.return_value = (
        SimpleNamespace(
            is_error=False,

            structured_content={
                "success": True,

                "data": {
                    "employee_id": 137
                },

                "error_code": None,

                "message": None,
            },
        )
    )

    response = asyncio.run(
        service.call_tool(
            "get_my_profile",
            {},
        )
    )

    assert response.success is True

    assert (
        response.data["employee_id"]
        == 137
    )

    connection.call_tool.assert_awaited_once_with(
        "get_my_profile",
        arguments={},
    )


def test_business_authorization_denial(
    mcp_client,
):

    service, connection = mcp_client

    connection.call_tool.return_value = (
        SimpleNamespace(
            is_error=False,

            structured_content={
                "success": False,

                "data": None,

                "error_code": "ACCESS_DENIED",

                "message": "Access denied.",
            },
        )
    )

    response = asyncio.run(
        service.call_tool(
            "get_my_profile",
            {},
        )
    )

    assert response.success is False

    assert (
        response.error_code
        == MCPErrorCode.ACCESS_DENIED
    )

    assert response.data is None


def test_disallowed_tool_rejected(
    mcp_client,
):

    service, connection = mcp_client

    with pytest.raises(
        MCPClientError,
        match="not allowed",
    ):

        asyncio.run(
            service.call_tool(
                "get_my_payroll",
                {},
            )
        )

    connection.call_tool.assert_not_awaited()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {
            "success": True,
            "data": None,
        },
        {
            "success": False,
            "data": {
                "employee_id": 37
            },
            "error_code": "ACCESS_DENIED",
        },
    ],
)
def test_invalid_mcp_response_rejected(
    mcp_client,
    payload,
):

    service, connection = mcp_client

    connection.call_tool.return_value = (
        SimpleNamespace(
            is_error=False,
            structured_content=payload,
        )
    )

    with pytest.raises(MCPClientError):

        asyncio.run(
            service.call_tool(
                "get_my_profile",
                {},
            )
        )


def test_mcp_protocol_error(
    mcp_client,
    caplog,
):

    service, connection = mcp_client

    connection.call_tool.return_value = (
        SimpleNamespace(
            is_error=True,

            structured_content={
                "secret": "sensitive-internal-data"
            },
        )
    )

    with pytest.raises(
        MCPClientError
    ) as exc_info:

        asyncio.run(
            service.call_tool(
                "get_my_profile",
                {},
            )
        )

    assert (
        "sensitive-internal-data"
        not in str(exc_info.value)
    )

    assert (
        "sensitive-internal-data"
        not in caplog.text
    )


def test_mcp_timeout(
    mcp_client,
):

    service, connection = mcp_client

    connection.call_tool.side_effect = (
        TimeoutError("MCP timeout")
    )

    with pytest.raises(MCPClientTimeout):

        asyncio.run(
            service.call_tool(
                "get_my_profile",
                {},
            )
        )