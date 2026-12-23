from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from backend.app.models import (
    Attendance,
    Department,
    Employee,
)
from backend.app.schemas.attendance import (
    AttendancePeriod,
    AttendanceRecord,
)


class AttendanceRepository:

    @staticmethod
    def employee_exists(
        db: Session,
        employee_id: int,
    ) -> bool:

        return db.scalar(
            select(Employee.id).where(
                Employee.id == employee_id
            )
        ) is not None

    @staticmethod
    def get_employee_records(
        db: Session,
        employee_id: int,
        period: AttendancePeriod,
    ) -> list[AttendanceRecord]:

        statement = (
            select(
                Attendance.work_date,
                Attendance.status,
                Attendance.check_in,
                Attendance.check_out,
                Attendance.scheduled_minutes,
                Attendance.worked_minutes,
            )
            .where(
                Attendance.employee_id == employee_id,
                Attendance.work_date >= period.start_date,
                Attendance.work_date <= period.end_date,
            )
            .order_by(Attendance.work_date)
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return [
            AttendanceRecord(**record)
            for record in records
        ]

    @staticmethod
    def _aggregate_columns():

        return (
            func.count(Attendance.id).label(
                "recorded_days"
            ),

            func.count(Attendance.id)
            .filter(
                Attendance.scheduled_minutes > 0
            )
            .label("scheduled_days"),

            func.count(Attendance.id)
            .filter(
                and_(
                    Attendance.scheduled_minutes > 0,
                    Attendance.worked_minutes > 0,
                )
            )
            .label("worked_days"),

            func.coalesce(
                func.sum(
                    Attendance.scheduled_minutes
                ),
                0,
            ).label("scheduled_minutes"),

            func.coalesce(
                func.sum(
                    Attendance.worked_minutes
                ),
                0,
            ).label("worked_minutes"),
        )

    @staticmethod
    def get_summary_rows(
        db: Session,
        period: AttendancePeriod,
        employee_id: int | None = None,
    ):

        status_expression = func.lower(
            func.trim(Attendance.status)
        )

        statement = (
            select(
                status_expression.label("status"),
                *AttendanceRepository._aggregate_columns(),
            )
            .where(
                Attendance.work_date >= period.start_date,
                Attendance.work_date <= period.end_date,
            )
            .group_by(status_expression)
        )

        if employee_id is not None:

            statement = statement.where(
                Attendance.employee_id == employee_id
            )

        return (
            db.execute(statement)
            .mappings()
            .all()
        )

    @staticmethod
    def get_department_summary_rows(
        db: Session,
        period: AttendancePeriod,
    ):

        status_expression = func.lower(
            func.trim(Attendance.status)
        )

        statement = (
            select(
                Department.id.label(
                    "department_id"
                ),
                Department.code.label(
                    "department_code"
                ),
                Department.name.label(
                    "department_name"
                ),
                status_expression.label("status"),
                *AttendanceRepository._aggregate_columns(),
            )
            .select_from(Attendance)
            .join(
                Department,
                Attendance.department_id
                == Department.id,
            )
            .where(
                Attendance.work_date >= period.start_date,
                Attendance.work_date <= period.end_date,
            )
            .group_by(
                Department.id,
                Department.code,
                Department.name,
                status_expression,
            )
            .order_by(Department.id)
        )

        return (
            db.execute(statement)
            .mappings()
            .all()
        )