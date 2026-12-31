from mcp.server import MCPServer

from backend.app.mcp_integration.executor import (
    execute_read_operation,
)

from backend.app.mcp_integration.schemas import (
    EmployeePayrollInput,
    EmployeeSalaryInput,
    MCPToolResponse,
)

from backend.app.schemas.payroll import (
    PayrollHistoryQuery,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.payroll_service import (
    PayrollService,
)


def register_payroll_tools(
    server: MCPServer,
    principal: AuthenticatedPrincipal,
) -> None:

    @server.tool()
    def get_my_payroll(
        filters: PayrollHistoryQuery,
    ) -> MCPToolResponse:
        """
        Retrieve payroll history for the
        authenticated employee.
        """

        return execute_read_operation(
            lambda db: PayrollService.get_my_payroll(
                db=db,
                principal=principal,
                filters=filters,
            )
        )

    @server.tool()
    def get_employee_payroll(
        request: EmployeePayrollInput,
    ) -> MCPToolResponse:
        """
        Retrieve payroll history for an authorized
        employee ID and payroll period.
        """

        filters = PayrollHistoryQuery.model_validate(
            request.model_dump(
                exclude={"employee_id"}
            )
        )

        return execute_read_operation(
            lambda db: PayrollService.get_employee_payroll(
                db=db,
                principal=principal,
                employee_id=request.employee_id,
                filters=filters,
            )
        )

    @server.tool()
    def get_my_salary(
        filters: SalaryHistoryQuery,
    ) -> MCPToolResponse:
        """
        Retrieve salary structure history for
        the authenticated employee.
        """

        return execute_read_operation(
            lambda db: PayrollService.get_my_salary(
                db=db,
                principal=principal,
                filters=filters,
            )
        )

    @server.tool()
    def get_employee_salary(
        request: EmployeeSalaryInput,
    ) -> MCPToolResponse:
        """
        Retrieve salary structure history for
        an authorized employee.
        """

        filters = SalaryHistoryQuery.model_validate(
            request.model_dump(
                exclude={"employee_id"}
            )
        )

        return execute_read_operation(
            lambda db: PayrollService.get_employee_salary(
                db=db,
                principal=principal,
                employee_id=request.employee_id,
                filters=filters,
            )
        )

    @server.tool()
    def get_organization_payroll(
        filters: PayrollSummaryQuery,
    ) -> MCPToolResponse:
        """
        Retrieve organization-wide payroll
        expenditure for a specified period.

        Requires organization-wide payroll
        read permission.
        """

        return execute_read_operation(
            lambda db: (
                PayrollService.get_organization_summary(
                    db=db,
                    principal=principal,
                    filters=filters,
                )
            )
        )

    @server.tool()
    def get_department_payroll(
        filters: PayrollSummaryQuery,
    ) -> MCPToolResponse:
        """
        Retrieve payroll expenditure grouped
        by department.
        """

        return execute_read_operation(
            lambda db: (
                PayrollService.get_department_summaries(
                    db=db,
                    principal=principal,
                    filters=filters,
                )
            )
        )