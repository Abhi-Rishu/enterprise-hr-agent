import asyncio

from unittest.mock import AsyncMock, Mock, patch

import pytest

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.mcp_integration.adapter import (
    build_mcp_tools,
    create_langchain_tool,
    run_async_safely,
)

from backend.app.mcp_integration.client import (
    EMPLOYEE_TOOLS,
    MCPClientError,
    MCPToolDefinition,
)

from backend.app.mcp_integration.schemas import (
    MCPErrorCode,
    MCPToolResponse,
)

from backend.app.schemas.ai import AgentType

from backend.app.services.employee_service import (
    EmployeeNotFound,
)


@pytest.fixture
def adapted_tool():

    client = Mock()

    client.call_tool = AsyncMock()

    definition = MCPToolDefinition(
        name="get_employee_profile",

        description="Retrieve an employee profile.",

        input_schema={
            "type": "object",

            "properties": {
                "employee_id": {
                    "type": "integer",
                    "minimum": 1,
                }
            },

            "required": [
                "employee_id"
            ],
        },
    )

    tool = create_langchain_tool(
        client=client,
        definition=definition,
    )

    return client, tool


def test_adapter_preserves_tool_metadata(
    adapted_tool,
):

    _, tool = adapted_tool

    assert tool.name == "get_employee_profile"

    assert (
        tool.description
        == "Retrieve an employee profile."
    )

    assert (
        tool.args_schema["additionalProperties"]
        is False
    )


def test_synchronous_tool_execution(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=True,

            data={
                "employee_id": 137
            },
        )
    )

    result = tool.invoke({
        "employee_id": 137
    })

    assert result == {
        "employee_id": 137
    }

    client.call_tool.assert_awaited_once_with(
        "get_employee_profile",
        {
            "employee_id": 137
        },
    )


def test_asynchronous_tool_execution(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=True,

            data={
                "employee_id": 137
            },
        )
    )

    result = asyncio.run(
        tool.ainvoke({
            "employee_id": 137
        })
    )

    assert result["employee_id"] == 137


def test_adapter_authorization_denial(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=False,

            error_code=(
                MCPErrorCode.ACCESS_DENIED
            ),
        )
    )

    with pytest.raises(AuthorizationDenied):

        tool.invoke({
            "employee_id": 37
        })


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {
            "employee_id": -1
        },
        {
            "employee_id": 37,
            "role": "admin",
        },
    ],
)
def test_invalid_arguments_rejected(
    adapted_tool,
    arguments,
):

    client, tool = adapted_tool

    with pytest.raises(ValueError):

        tool.invoke(arguments)

    client.call_tool.assert_not_awaited()


def test_adapter_business_validation_error(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=False,

            error_code=(
                MCPErrorCode.INVALID_ARGUMENTS
            ),
        )
    )

    with pytest.raises(ValueError):

        tool.invoke({
            "employee_id": 137
        })


def test_adapter_employee_not_found(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=False,

            error_code=MCPErrorCode.NOT_FOUND,
        )
    )

    with pytest.raises(EmployeeNotFound):

        tool.invoke({
            "employee_id": 999999
        })


def test_adapter_tool_failure(
    adapted_tool,
):

    client, tool = adapted_tool

    client.call_tool.return_value = (
        MCPToolResponse(
            success=False,

            error_code=MCPErrorCode.TOOL_ERROR,
        )
    )

    with pytest.raises(MCPClientError):

        tool.invoke({
            "employee_id": 137
        })


def test_unsupported_agent_rejected():

    with pytest.raises(MCPClientError):

        build_mcp_tools(
            principal=Mock(),
            agent_type=AgentType.HR_POLICY,
        )


def test_employee_tool_builder():

    principal = Mock()

    definitions = [
        MCPToolDefinition(
            name=name,

            description=f"Execute {name}.",

            input_schema={
                "type": "object",
                "properties": {},
            },
        )

        for name in sorted(
            EMPLOYEE_TOOLS
        )
    ]

    with patch(
        "backend.app.mcp_integration.adapter."
        "HRMCPClient"
    ) as client_class:

        client = client_class.return_value

        client.list_tools = AsyncMock(
            return_value=definitions
        )

        tools = build_mcp_tools(
            principal=principal,
            agent_type=AgentType.EMPLOYEE,
        )

    assert len(tools) == 4

    assert {
        tool.name
        for tool in tools
    } == EMPLOYEE_TOOLS

    client_class.assert_called_once_with(
        principal=principal,
        allowed_tools=EMPLOYEE_TOOLS,
    )


def test_sync_bridge_rejects_active_event_loop():

    operation = Mock()

    async def execute():

        with pytest.raises(MCPClientError):

            run_async_safely(operation)

    asyncio.run(execute())

    operation.assert_not_called()