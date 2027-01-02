import asyncio

from collections.abc import (
    Awaitable,
    Callable,
)
from copy import deepcopy
from typing import TypeVar

from jsonschema import Draft202012Validator

from jsonschema.exceptions import (
    SchemaError,
    ValidationError as JSONSchemaValidationError,
)

from langchain_core.tools import (
    BaseTool,
    StructuredTool,
)

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.mcp_integration.client import (
    ATTENDANCE_TOOLS,
    EMPLOYEE_TOOLS,
    LEAVE_TOOLS,
    PAYROLL_TOOLS,
    POLICY_TOOLS,
    HRMCPClient,
    MCPClientError,
    MCPToolDefinition,
)

from backend.app.mcp_integration.schemas import (
    MCPErrorCode,
)

from backend.app.schemas.ai import AgentType

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.employee_service import (
    EmployeeNotFound,
)


T = TypeVar("T")


AGENT_TOOL_ALLOWLISTS = {
    AgentType.EMPLOYEE: EMPLOYEE_TOOLS,

    AgentType.ATTENDANCE: ATTENDANCE_TOOLS,

    AgentType.PAYROLL: PAYROLL_TOOLS,

    AgentType.LEAVE: LEAVE_TOOLS,

    AgentType.HR_POLICY: POLICY_TOOLS,
}


def run_async_safely(
    operation: Callable[[], Awaitable[T]],
) -> T:
    """
    Execute an asynchronous MCP operation from
    the existing synchronous agent workflow.
    """

    try:

        asyncio.get_running_loop()

    except RuntimeError:

        return asyncio.run(
            operation()
        )

    raise MCPClientError(
        "Use the asynchronous MCP interface "
        "inside an active event loop."
    )


def create_langchain_tool(
    client: HRMCPClient,
    definition: MCPToolDefinition,
) -> BaseTool:
    """
    Convert a trusted MCP tool definition into
    a LangChain StructuredTool.
    """

    schema = deepcopy(
        definition.input_schema
    )

    if schema.get("type") != "object":

        raise MCPClientError(
            "Unsupported MCP input schema."
        )

    schema.setdefault("properties", {})

    schema["additionalProperties"] = False

    try:

        Draft202012Validator.check_schema(
            schema
        )

    except SchemaError:

        raise MCPClientError(
            "Invalid MCP input schema."
        ) from None

    validator = Draft202012Validator(
        schema
    )

    async def execute_async(
        **arguments,
    ) -> dict:

        try:

            validator.validate(arguments)

        except JSONSchemaValidationError:

            raise ValueError(
                "Invalid MCP tool arguments."
            ) from None

        result = await client.call_tool(
            definition.name,
            arguments,
        )

        if result.success:

            if result.data is None:

                raise MCPClientError(
                    "MCP tool returned no data."
                )

            return result.data

        if (
            result.error_code
            == MCPErrorCode.ACCESS_DENIED
        ):

            raise AuthorizationDenied(
                "Access denied."
            )

        if (
            result.error_code
            == MCPErrorCode.INVALID_ARGUMENTS
        ):

            raise ValueError(
                "Invalid MCP tool arguments."
            )

        if (
            result.error_code
            == MCPErrorCode.NOT_FOUND
        ):

            raise EmployeeNotFound(
                "Employee not found."
            )

        raise MCPClientError(
            "MCP tool execution failed."
        )

    def execute_sync(
        **arguments,
    ) -> dict:

        return run_async_safely(
            lambda: execute_async(
                **arguments
            )
        )

    return StructuredTool.from_function(
        func=execute_sync,

        coroutine=execute_async,

        name=definition.name,

        description=(
            definition.description
            or f"Execute {definition.name}."
        ),

        args_schema=schema,

        infer_schema=False,
    )


async def build_mcp_tools_async(
    principal: AuthenticatedPrincipal,
    agent_type: AgentType,
) -> list[BaseTool]:

    allowed_tools = AGENT_TOOL_ALLOWLISTS.get(
        agent_type
    )

    if allowed_tools is None:

        raise MCPClientError(
            "MCP tools are unavailable "
            "for this agent type."
        )

    client = HRMCPClient(
        principal=principal,

        allowed_tools=allowed_tools,
    )

    definitions = await client.list_tools()

    return [
        create_langchain_tool(
            client=client,
            definition=definition,
        )
        for definition in definitions
    ]


def build_mcp_tools(
    principal: AuthenticatedPrincipal,
    agent_type: AgentType,
) -> list[BaseTool]:

    return run_async_safely(
        lambda: build_mcp_tools_async(
            principal=principal,
            agent_type=agent_type,
        )
    )