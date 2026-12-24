
from datetime import date

from langchain_core.tools import BaseTool, tool

from backend.app.agents.context import AgentContext
from backend.app.schemas.attendance import AttendancePeriod
from backend.app.services.attendance_service import (
    AttendanceService,
)


def build_attendance_tools(
    context: AgentContext,
) -> list[BaseTool]:
    """
    Build read-only attendance tools bound to
    a trusted authenticated request context.
    """

    @tool
    def get_my_attendance(
        start_date: date,
        end_date: date,
    ) -> dict:
        """
        Retrieve the authenticated employee's attendance
        report for an inclusive date range.

        Dates must use YYYY-MM-DD format.
        The report includes daily attendance records,
        working minutes, absence counts and attendance rates.
        """

        period = AttendancePeriod(
            start_date=start_date,
            end_date=end_date,
        )

        result = AttendanceService.get_my_report(
            db=context.db,
            principal=context.principal,
            period=period,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_attendance(
        employee_id: int,
        start_date: date,
        end_date: date,
    ) -> dict:
        """
        Retrieve attendance records and statistics for
        a specific employee by numeric employee ID.

        Access is subject to backend authorization.
        Dates must use YYYY-MM-DD format.
        """

        if employee_id <= 0:

            raise ValueError(
                "Employee ID must be positive."
            )

        period = AttendancePeriod(
            start_date=start_date,
            end_date=end_date,
        )

        result = AttendanceService.get_employee_report(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
            period=period,
        )

        return result.model_dump(mode="json")

    @tool
    def get_organization_attendance(
        start_date: date,
        end_date: date,
    ) -> dict:
        """
        Retrieve organization-wide attendance statistics
        for an inclusive date range.

        Includes scheduled employee-days, worked days,
        absent days, working minutes, attendance rates,
        absenteeism rates and status counts.

        Requires organization-wide attendance permission.
        Dates must use YYYY-MM-DD format.
        """

        period = AttendancePeriod(
            start_date=start_date,
            end_date=end_date,
        )

        result = (
            AttendanceService.get_organization_summary(
                db=context.db,
                principal=context.principal,
                period=period,
            )
        )

        return result.model_dump(mode="json")

    @tool
    def get_department_attendance(
        start_date: date,
        end_date: date,
    ) -> list[dict]:
        """
        Retrieve attendance statistics grouped by department
        for an inclusive date range.

        Includes department-wise worked-day rates,
        absenteeism rates and attendance status counts.

        Requires organization-wide attendance permission.
        Dates must use YYYY-MM-DD format.
        """

        period = AttendancePeriod(
            start_date=start_date,
            end_date=end_date,
        )

        results = (
            AttendanceService.get_department_summaries(
                db=context.db,
                principal=context.principal,
                period=period,
            )
        )

        return [
            result.model_dump(mode="json")
            for result in results
        ]

    return [
        get_my_attendance,
        get_employee_attendance,
        get_organization_attendance,
        get_department_attendance,
    ]
