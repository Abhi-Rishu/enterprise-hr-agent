
from datetime import date

from langchain_core.tools import BaseTool, tool

from backend.app.agents.context import AgentContext
from backend.app.schemas.payroll import (
    PayrollHistoryQuery,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
)
from backend.app.services.payroll_service import (
    PayrollService,
)


def build_payroll_tools(
    context: AgentContext,
) -> list[BaseTool]:
    """
    Build secure read-only payroll tools bound
    to an authenticated request context.
    """

    @tool
    def get_my_payroll(
        start_month: date,
        end_month: date,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve the authenticated employee's payroll
        history for an inclusive range of payroll months.

        Both dates must be the first day of a month,
        using YYYY-MM-01 format.

        Returns gross pay, deductions, net pay,
        currency, payroll status and payment date.

        Supports optional status filtering and pagination.
        """

        filters = PayrollHistoryQuery(
            start_month=start_month,
            end_month=end_month,
            status=status,
            limit=limit,
            offset=offset,
        )

        result = PayrollService.get_my_payroll(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_payroll(
        employee_id: int,
        start_month: date,
        end_month: date,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve payroll history for a specific
        employee identified by numeric employee ID.

        Both dates must use YYYY-MM-01 format.

        Access is subject to backend authorization.
        Returns gross pay, deductions, net pay,
        currency, payroll status and payment date.
        """

        if employee_id <= 0:

            raise ValueError(
                "Employee ID must be positive."
            )

        filters = PayrollHistoryQuery(
            start_month=start_month,
            end_month=end_month,
            status=status,
            limit=limit,
            offset=offset,
        )

        result = PayrollService.get_employee_payroll(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_my_salary(
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve the authenticated employee's salary
        structure history, ordered newest first.

        Includes basic salary, HRA, other allowances,
        monthly gross salary, currency and effective dates.

        Supports pagination.
        """

        filters = SalaryHistoryQuery(
            limit=limit,
            offset=offset,
        )

        result = PayrollService.get_my_salary(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_salary(
        employee_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve salary structure history for a specific
        employee identified by numeric employee ID.

        Includes basic salary, HRA, allowances,
        monthly gross salary and effective dates.

        Access is subject to backend authorization.
        """

        if employee_id <= 0:

            raise ValueError(
                "Employee ID must be positive."
            )

        filters = SalaryHistoryQuery(
            limit=limit,
            offset=offset,
        )

        result = PayrollService.get_employee_salary(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_organization_payroll(
        start_month: date,
        end_month: date,
        status: str | None = None,
        department_id: int | None = None,
    ) -> dict:
        """
        Retrieve aggregate payroll statistics for
        an inclusive range of payroll months.

        Both dates must use YYYY-MM-01 format.

        Includes payroll record counts, total gross pay,
        total deductions and total net pay, grouped by
        currency and payroll status.

        Optionally filter by status or department ID.
        Requires organization-wide payroll permission.
        """

        filters = PayrollSummaryQuery(
            start_month=start_month,
            end_month=end_month,
            status=status,
            department_id=department_id,
        )

        result = PayrollService.get_organization_summary(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_department_payroll(
        start_month: date,
        end_month: date,
        status: str | None = None,
        department_id: int | None = None,
    ) -> list[dict]:
        """
        Retrieve payroll statistics grouped by department
        for an inclusive range of payroll months.

        Both dates must use YYYY-MM-01 format.

        Includes gross pay, deductions, net pay,
        record counts, currencies and payroll statuses.

        Optionally filter by status or department ID.
        Requires organization-wide payroll permission.
        """

        filters = PayrollSummaryQuery(
            start_month=start_month,
            end_month=end_month,
            status=status,
            department_id=department_id,
        )

        results = PayrollService.get_department_summaries(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return [
            result.model_dump(mode="json")
            for result in results
        ]

    return [
        get_my_payroll,
        get_employee_payroll,
        get_my_salary,
        get_employee_salary,
        get_organization_payroll,
        get_department_payroll,
    ]
