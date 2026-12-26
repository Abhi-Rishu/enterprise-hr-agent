
from langchain_core.tools import BaseTool, tool

from backend.app.agents.context import AgentContext
from backend.app.schemas.leave import (
    LeaveYearQuery,
    LeaveRequestQuery,
)
from backend.app.services.leave_service import LeaveService


def build_leave_tools(
    context: AgentContext,
) -> list[BaseTool]:
    """
    Build secure read-only leave tools bound
    to a trusted authenticated request context.
    """

    @tool
    def get_my_leave_balances(
        leave_year: int,
    ) -> dict:
        """
        Retrieve the authenticated employee's leave
        balances for a specific calendar year.

        Includes allocated, used, reserved and
        available leave days grouped by leave type.

        Also indicates whether each leave type is paid.
        """

        filters = LeaveYearQuery(
            leave_year=leave_year,
        )

        result = LeaveService.get_my_balances(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_leave_balances(
        employee_id: int,
        leave_year: int,
    ) -> dict:
        """
        Retrieve leave balances for a specific employee
        identified by numeric employee ID.

        Includes allocated, used, reserved and
        available leave days grouped by leave type.

        Access is subject to backend authorization.
        """

        if employee_id <= 0:

            raise ValueError(
                "Employee ID must be positive."
            )

        filters = LeaveYearQuery(
            leave_year=leave_year,
        )

        result = LeaveService.get_employee_balances(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_my_leave_requests(
        leave_year: int,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve the authenticated employee's leave
        requests for a specific calendar year.

        Includes request ID, leave type, start date,
        end date, requested days, status and decision date.

        Supports optional status filtering and pagination.
        Results are ordered by start date, newest first.
        """

        filters = LeaveRequestQuery(
            leave_year=leave_year,
            status=status,
            limit=limit,
            offset=offset,
        )

        result = LeaveService.get_my_requests(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_leave_requests(
        employee_id: int,
        leave_year: int,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Retrieve leave request history for a specific
        employee identified by numeric employee ID.

        Supports leave year, optional status filtering
        and pagination.

        Returns request dates, requested days, leave type,
        request status and decision date.

        Access is subject to backend authorization.
        """

        if employee_id <= 0:

            raise ValueError(
                "Employee ID must be positive."
            )

        filters = LeaveRequestQuery(
            leave_year=leave_year,
            status=status,
            limit=limit,
            offset=offset,
        )

        result = LeaveService.get_employee_requests(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_organization_leave_summary(
        leave_year: int,
    ) -> dict:
        """
        Retrieve organization-wide leave statistics
        for a specific calendar year.

        Includes total leave requests, total requested
        days and a breakdown by leave type and status.

        Requires organization-wide leave read permission.
        """

        filters = LeaveYearQuery(
            leave_year=leave_year,
        )

        result = LeaveService.get_organization_summary(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    return [
        get_my_leave_balances,
        get_employee_leave_balances,
        get_my_leave_requests,
        get_employee_leave_requests,
        get_organization_leave_summary,
    ]
