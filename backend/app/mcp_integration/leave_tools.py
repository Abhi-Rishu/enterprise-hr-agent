from mcp.server import MCPServer

from backend.app.mcp_integration.executor import (
    execute_read_operation,
)

from backend.app.mcp_integration.schemas import (
    EmployeeLeaveYearInput,
    EmployeeLeaveRequestInput,
    MCPToolResponse,
)

from backend.app.schemas.leave import (
    LeaveYearQuery,
    LeaveRequestQuery,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.leave_service import (
    LeaveService,
)


def register_leave_tools(
    server: MCPServer,
    principal: AuthenticatedPrincipal,
) -> None:

    @server.tool()
    def get_my_leave_balances(
        filters: LeaveYearQuery,
    ) -> MCPToolResponse:
        """
        Retrieve remaining leave balances for
        the authenticated employee.
        """

        return execute_read_operation(
            lambda db: LeaveService.get_my_balances(
                db=db,
                principal=principal,
                filters=filters,
            )
        )

    @server.tool()
    def get_employee_leave_balances(
        request: EmployeeLeaveYearInput,
    ) -> MCPToolResponse:
        """
        Retrieve leave balances for an authorized
        employee and leave year.
        """

        filters = LeaveYearQuery.model_validate(
            request.model_dump(
                exclude={"employee_id"}
            )
        )

        return execute_read_operation(
            lambda db: LeaveService.get_employee_balances(
                db=db,
                principal=principal,
                employee_id=request.employee_id,
                filters=filters,
            )
        )

    @server.tool()
    def get_my_leave_requests(
        filters: LeaveRequestQuery,
    ) -> MCPToolResponse:
        """
        Retrieve leave request history for the
        authenticated employee.
        """

        return execute_read_operation(
            lambda db: LeaveService.get_my_requests(
                db=db,
                principal=principal,
                filters=filters,
            )
        )

    @server.tool()
    def get_employee_leave_requests(
        request: EmployeeLeaveRequestInput,
    ) -> MCPToolResponse:
        """
        Retrieve leave request history for
        an authorized employee.
        """

        filters = LeaveRequestQuery.model_validate(
            request.model_dump(
                exclude={"employee_id"}
            )
        )

        return execute_read_operation(
            lambda db: LeaveService.get_employee_requests(
                db=db,
                principal=principal,
                employee_id=request.employee_id,
                filters=filters,
            )
        )

    @server.tool()
    def get_organization_leave(
        filters: LeaveYearQuery,
    ) -> MCPToolResponse:
        """
        Retrieve organization-wide leave request
        statistics for a specified year.

        Requires organization-wide leave read
        permission.
        """

        return execute_read_operation(
            lambda db: (
                LeaveService.get_organization_summary(
                    db=db,
                    principal=principal,
                    filters=filters,
                )
            )
        )