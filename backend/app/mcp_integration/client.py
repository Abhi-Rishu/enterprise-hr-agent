import asyncio
import logging
import math

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from mcp import Client

from backend.app.mcp_integration.hr_server import (
    create_hr_mcp_server,
)

from backend.app.mcp_integration.schemas import (
    MCPToolResponse,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


logger = logging.getLogger(__name__)


EMPLOYEE_TOOLS = frozenset({
    "get_my_profile",
    "get_employee_profile",
    "search_employees",
    "get_department_summary",
})


ATTENDANCE_TOOLS = frozenset({
    "get_my_attendance",
    "get_employee_attendance",
    "get_organization_attendance",
    "get_department_attendance",
})


PAYROLL_TOOLS = frozenset({
    "get_my_payroll",
    "get_employee_payroll",
    "get_my_salary",
    "get_employee_salary",
    "get_organization_payroll",
    "get_department_payroll",
})


LEAVE_TOOLS = frozenset({
    "get_my_leave_balances",
    "get_employee_leave_balances",
    "get_my_leave_requests",
    "get_employee_leave_requests",
    "get_organization_leave",
})
POLICY_TOOLS = frozenset({
    "search_hr_policies",
})


ALL_HR_TOOLS = (
    EMPLOYEE_TOOLS
    | ATTENDANCE_TOOLS
    | PAYROLL_TOOLS
    | LEAVE_TOOLS
    | POLICY_TOOLS
)


class MCPClientError(RuntimeError):
    """Raised when an MCP client operation fails."""


class MCPClientTimeout(MCPClientError):
    """Raised when an MCP operation times out."""


@dataclass(frozen=True, slots=True)
class MCPToolDefinition:

    name: str

    description: str

    input_schema: dict[str, Any]


class HRMCPClient:

    def __init__(
        self,
        principal: AuthenticatedPrincipal,
        allowed_tools: frozenset[str],
        timeout_seconds: float = 30.0,
    ):

        if (
            not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):

            raise ValueError(
                "MCP timeout must be positive and finite."
            )

        if not allowed_tools:

            raise ValueError(
                "At least one MCP tool must be allowed."
            )

        if not allowed_tools.issubset(ALL_HR_TOOLS):

            raise ValueError(
                "Unknown MCP tools in allowlist."
            )

        self._allowed_tools = frozenset(
            allowed_tools
        )

        self._timeout_seconds = timeout_seconds

        self._server = create_hr_mcp_server(
            principal=principal
        )

    @asynccontextmanager
    async def _connection(self):

        try:

            async with asyncio.timeout(
                self._timeout_seconds
            ):

                async with Client(
                    self._server
                ) as client:

                    yield client

        except TimeoutError:

            logger.warning(
                "MCP operation timed out."
            )

            raise MCPClientTimeout(
                "The MCP operation timed out."
            ) from None

        except MCPClientError:

            raise

        except Exception as exc:

            logger.error(
                "MCP connection failed: %s",
                type(exc).__name__,
            )

            raise MCPClientError(
                "Unable to complete the MCP operation."
            ) from None

    async def list_tools(
        self,
    ) -> list[MCPToolDefinition]:

        async with self._connection() as client:

            result = await client.list_tools()

        definitions = {}

        for tool in result.tools:

            if tool.name not in self._allowed_tools:

                continue

            if tool.name in definitions:

                raise MCPClientError(
                    "Duplicate MCP tool definition."
                )

            definitions[tool.name] = MCPToolDefinition(
                name=tool.name,
                description=tool.description or "",
                input_schema=tool.input_schema,
            )

        missing_tools = (
            self._allowed_tools
            - definitions.keys()
        )

        if missing_tools:

            logger.error(
                "Required MCP tools are missing."
            )

            raise MCPClientError(
                "Required MCP tools are unavailable."
            )

        return [
            definitions[name]
            for name in sorted(definitions)
        ]

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> MCPToolResponse:

        if tool_name not in self._allowed_tools:

            raise MCPClientError(
                "The requested MCP tool is not allowed."
            )

        if not isinstance(arguments, dict):

            raise MCPClientError(
                "Invalid MCP tool arguments."
            )

        async with self._connection() as client:

            result = await client.call_tool(
                tool_name,
                arguments=arguments,
            )

        if result.is_error:

            logger.error(
                "MCP tool execution error | tool=%s",
                tool_name,
            )

            raise MCPClientError(
                "MCP tool execution failed."
            )

        payload = result.structured_content

        if not isinstance(payload, dict):

            raise MCPClientError(
                "Invalid MCP tool response."
            )

        if type(payload.get("success")) is not bool:

            raise MCPClientError(
                "Invalid MCP tool response."
            )

        try:

            response = MCPToolResponse.model_validate(
                payload
            )

        except Exception:

            raise MCPClientError(
                "Invalid MCP tool response."
            ) from None

        if response.success:

            if (
                response.data is None
                or response.error_code is not None
            ):

                raise MCPClientError(
                    "Inconsistent MCP success response."
                )

        else:

            if (
                response.data is not None
                or response.error_code is None
            ):

                raise MCPClientError(
                    "Inconsistent MCP failure response."
                )

        return response