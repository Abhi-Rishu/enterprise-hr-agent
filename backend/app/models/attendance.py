from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.employee import Employee
from backend.app.models.department import Department


class Attendance(TimestampMixin, Base):

    __tablename__ = "attendance"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "work_date",
            name="uq_attendance_employee_date"
        ),

        CheckConstraint(
            "status IN ('present', 'absent', 'leave', "
            "'remote', 'half_day', 'holiday', 'weekly_off')",
            name="valid_status"
        ),

        CheckConstraint(
            "scheduled_minutes BETWEEN 0 AND 1440",
            name="valid_scheduled_minutes"
        ),

        CheckConstraint(
            "worked_minutes BETWEEN 0 AND 1440",
            name="valid_worked_minutes"
        ),

        CheckConstraint(
            "(status IN ('holiday', 'weekly_off') "
            "AND scheduled_minutes = 0) OR "
            "(status NOT IN ('holiday', 'weekly_off') "
            "AND scheduled_minutes > 0)",
            name="valid_work_schedule"
        ),

        CheckConstraint(
            "status NOT IN ('absent', 'leave') "
            "OR worked_minutes = 0",
            name="valid_absence_minutes"
        ),

        CheckConstraint(
            "check_out IS NULL OR "
            "(check_in IS NOT NULL AND check_out >= check_in)",
            name="valid_check_times"
        ),

        Index(
            "ix_attendance_department_date",
            "department_id",
            "work_date"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False
    )

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False
    )

    work_date: Mapped[date] = mapped_column(
        Date,
        index=True,
        nullable=False
    )

    check_in: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    check_out: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    scheduled_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    worked_minutes: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        index=True,
        nullable=False
    )

    employee: Mapped[Employee] = relationship("Employee")

    department: Mapped[Department] = relationship("Department")