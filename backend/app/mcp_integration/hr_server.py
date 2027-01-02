from mcp.server import MCPServer

from backend.app.mcp_integration.executor import (
    execute_read_operation,
)

from backend.app.mcp_integration.employee_tools import (
    register_employee_tools,
)

from backend.app.mcp_integration.leave_tools import (
    register_leave_tools,
)

from backend.app.mcp_integration.payroll_tools import (
    register_payroll_tools,
)

from backend.app.mcp_integration.schemas import (
    EmployeeAttendanceInput,
    MCPToolResponse,
)

from backend.app.schemas.attendance import (
    AttendancePeriod,
)

from backend.app.services.attendance_service import (
    AttendanceService,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.mcp_integration.policy_tools import (
    register_policy_tools,
)

def create_hr_mcp_server(
    principal: AuthenticatedPrincipal,
) -> MCPServer:
    """
    Create an isolated HR MCP server bound
    to a trusted authenticated principal.
    """

    server = MCPServer(
        "WorkforceIQ HR Tools"
    )

    @server.tool()
    def get_my_attendance(
        period: AttendancePeriod,
    ) -> MCPToolResponse:
        """
        Retrieve attendance records for
        the authenticated employee.
        """

        return execute_read_operation(
            lambda db: AttendanceService.get_my_report(
                db=db,
                principal=principal,
                period=period,
            )
        )

    @server.tool()
    def get_employee_attendance(
        request: EmployeeAttendanceInput,
    ) -> MCPToolResponse:
        """
        Retrieve attendance records for
        an authorized employee.
        """

        period = AttendancePeriod(
            start_date=request.start_date,
            end_date=request.end_date,
        )

        return execute_read_operation(
            lambda db: AttendanceService.get_employee_report(
                db=db,
                principal=principal,
                employee_id=request.employee_id,
                period=period,
            )
        )

    @server.tool()
    def get_organization_attendance(
        period: AttendancePeriod,
    ) -> MCPToolResponse:
        """
        Retrieve organization-wide attendance
        statistics for a specified period.
        """

        return execute_read_operation(
            lambda db: (
                AttendanceService.get_organization_summary(
                    db=db,
                    principal=principal,
                    period=period,
                )
            )
        )

    @server.tool()
    def get_department_attendance(
        period: AttendancePeriod,
    ) -> MCPToolResponse:
        """
        Retrieve attendance and absenteeism
        statistics grouped by department.
        """

        return execute_read_operation(
            lambda db: (
                AttendanceService.get_department_summaries(
                    db=db,
                    principal=principal,
                    period=period,
                )
            )
        )

    register_employee_tools(
        server=server,
        principal=principal,
    )

    register_payroll_tools(
        server=server,
        principal=principal,
    )

    register_leave_tools(
    server=server,
    principal=principal,
    )

    register_policy_tools(
        server=server,
        principal=principal,
    )

    return server

    
    