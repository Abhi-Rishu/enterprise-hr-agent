from typing import Annotated

from mcp.server import MCPServer

from pydantic import Field

from backend.app.mcp_integration.executor import (
    execute_read_operation,
)

from backend.app.mcp_integration.schemas import (
    MCPToolResponse,
)

from backend.app.schemas.employee import (
    EmployeeDirectoryQuery,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.employee_service import (
    EmployeeService,
)


def register_employee_tools(
    server: MCPServer,
    principal: AuthenticatedPrincipal,
) -> None:

    @server.tool()
    def get_my_profile() -> MCPToolResponse:
        """
        Retrieve the profile of the
        authenticated employee.
        """

        return execute_read_operation(
            lambda db: EmployeeService.get_my_profile(
                db=db,
                principal=principal,
            )
        )

    @server.tool()
    def get_employee_profile(
        employee_id: Annotated[
            int,
            Field(gt=0),
        ],
    ) -> MCPToolResponse:
        """
        Retrieve an authorized employee
        profile by numeric employee ID.
        """

        return execute_read_operation(
            lambda db: EmployeeService.get_profile(
                db=db,
                principal=principal,
                employee_id=employee_id,
            )
        )

    @server.tool()
    def search_employees(
        filters: EmployeeDirectoryQuery,
    ) -> MCPToolResponse:
        """
        Search the employee directory by
        keyword or department.

        Supports pagination and requires
        organization-wide employee read
        permission.
        """

        return execute_read_operation(
            lambda db: EmployeeService.search_employees(
                db=db,
                principal=principal,
                filters=filters,
            )
        )

    @server.tool()
    def get_department_summary() -> MCPToolResponse:
        """
        Retrieve employee counts grouped
        by department.

        Requires organization-wide employee
        read permission.
        """

        return execute_read_operation(
            lambda db: (
                EmployeeService.get_department_summary(
                    db=db,
                    principal=principal,
                )
            )
        )