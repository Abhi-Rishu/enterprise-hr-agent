from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.department import Department
    from backend.app.models.user import User


class Employee(TimestampMixin, Base):

    __tablename__ = "employees"

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'inactive', 'terminated')",
            name="valid_status"
        ),

        CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract')",
            name="valid_employment_type"
        ),

        CheckConstraint(
            "manager_id IS NULL OR manager_id <> id",
            name="manager_not_self"
        ),

        CheckConstraint(
            "termination_date IS NULL OR termination_date >= hire_date",
            name="valid_termination_date"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_code: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    work_email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    job_title: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False
    )

    manager_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"),
        index=True
    )

    hire_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    termination_date: Mapped[date | None] = mapped_column(Date)

    employment_type: Mapped[str] = mapped_column(
        String(20),
        default="full_time",
        server_default="full_time",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        server_default="active",
        index=True,
        nullable=False
    )

    department: Mapped[Department] = relationship(
        "Department",
        back_populates="employees"
    )

    manager: Mapped[Employee | None] = relationship(
        "Employee",
        remote_side=[id],
        back_populates="direct_reports"
    )

    direct_reports: Mapped[list[Employee]] = relationship(
        "Employee",
        back_populates="manager"
    )

    user: Mapped[User | None] = relationship(
        "User",
        back_populates="employee",
        uselist=False
    )