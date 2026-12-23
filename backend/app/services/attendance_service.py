from collections import defaultdict

from sqlalchemy.orm import Session

from backend.app.core.access_policies import (
    EmployeeResource,
    authorize_employee_read,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
    ensure_permissions,
)
from backend.app.core.permissions import (
    PermissionCode,
)
from backend.app.repositories.attendance_repository import (
    AttendanceRepository,
)
from backend.app.schemas.attendance import (
    AttendancePeriod,
    AttendanceSummary,
    DepartmentAttendanceSummary,
    EmployeeAttendanceReport,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)


def calculate_rate(
    numerator: int,
    denominator: int,
) -> float | None:

    if denominator == 0:
        return None

    return round(
        numerator / denominator * 100,
        2,
    )


def build_summary(
    period: AttendancePeriod,
    rows,
) -> AttendanceSummary:

    recorded_days = 0
    scheduled_days = 0
    worked_days = 0
    absent_days = 0

    scheduled_minutes = 0
    worked_minutes = 0

    status_counts = {}

    for row in rows:

        recorded_days += row["recorded_days"]
        scheduled_days += row["scheduled_days"]
        worked_days += row["worked_days"]

        scheduled_minutes += row["scheduled_minutes"]
        worked_minutes += row["worked_minutes"]

        status = row["status"]

        status_counts[status] = (
            status_counts.get(status, 0)
            + row["recorded_days"]
        )

        if status == "absent":

            absent_days += row["scheduled_days"]

    return AttendanceSummary(
        start_date=period.start_date,
        end_date=period.end_date,

        data_available=recorded_days > 0,

        recorded_employee_days=recorded_days,
        scheduled_employee_days=scheduled_days,
        worked_employee_days=worked_days,
        absent_employee_days=absent_days,

        total_scheduled_minutes=scheduled_minutes,
        total_worked_minutes=worked_minutes,

        worked_day_rate_percent=calculate_rate(
            worked_days,
            scheduled_days,
        ),

        absenteeism_rate_percent=calculate_rate(
            absent_days,
            scheduled_days,
        ),

        status_counts=status_counts,
    )


class AttendanceService:

    @staticmethod
    def get_employee_report(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
        period: AttendancePeriod,
    ) -> EmployeeAttendanceReport:

        authorize_employee_read(
            principal=principal,
            target_employee_id=employee_id,
            resource=EmployeeResource.ATTENDANCE,
        )

        if not AttendanceRepository.employee_exists(
            db,
            employee_id,
        ):
            raise EmployeeNotFound(
                "Employee not found."
            )

        rows = AttendanceRepository.get_summary_rows(
            db=db,
            period=period,
            employee_id=employee_id,
        )

        records = (
            AttendanceRepository.get_employee_records(
                db=db,
                employee_id=employee_id,
                period=period,
            )
        )

        return EmployeeAttendanceReport(
            employee_id=employee_id,
            summary=build_summary(period, rows),
            records=records,
        )

    @staticmethod
    def get_my_report(
        db: Session,
        principal: AuthenticatedPrincipal,
        period: AttendancePeriod,
    ) -> EmployeeAttendanceReport:

        if principal.employee_id is None:
            raise AuthorizationDenied(
                "Access denied."
            )

        return AttendanceService.get_employee_report(
            db=db,
            principal=principal,
            employee_id=principal.employee_id,
            period=period,
        )

    @staticmethod
    def get_organization_summary(
        db: Session,
        principal: AuthenticatedPrincipal,
        period: AttendancePeriod,
    ) -> AttendanceSummary:

        ensure_permissions(
            principal,
            PermissionCode.ATTENDANCE_READ_ALL,
        )

        rows = AttendanceRepository.get_summary_rows(
            db=db,
            period=period,
        )

        return build_summary(
            period,
            rows,
        )

    @staticmethod
    def get_department_summaries(
        db: Session,
        principal: AuthenticatedPrincipal,
        period: AttendancePeriod,
    ) -> list[DepartmentAttendanceSummary]:

        ensure_permissions(
            principal,
            PermissionCode.ATTENDANCE_READ_ALL,
        )

        rows = (
            AttendanceRepository
            .get_department_summary_rows(
                db=db,
                period=period,
            )
        )

        groups = defaultdict(list)

        for row in rows:

            groups[
                row["department_id"]
            ].append(row)

        results = []

        for department_id, department_rows in (
            groups.items()
        ):

            first = department_rows[0]

            results.append(
                DepartmentAttendanceSummary(
                    department_id=department_id,

                    department_code=(
                        first["department_code"]
                    ),

                    department_name=(
                        first["department_name"]
                    ),

                    summary=build_summary(
                        period,
                        department_rows,
                    ),
                )
            )

        results.sort(
            key=lambda item: (
                item.summary.absenteeism_rate_percent
                is None,

                -(
                    item.summary.absenteeism_rate_percent
                    or 0
                ),

                item.department_id,
            )
        )

        return results