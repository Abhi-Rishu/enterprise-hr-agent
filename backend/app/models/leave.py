from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    true
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.employee import Employee
from backend.app.models.user import User


class LeaveType(TimestampMixin, Base):

    __tablename__ = "leave_types"

    __table_args__ = (
        CheckConstraint(
            "annual_entitlement >= 0",
            name="valid_entitlement"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    code: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    annual_entitlement: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False
    )

    is_paid: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False
    )


class LeaveBalance(TimestampMixin, Base):

    __tablename__ = "leave_balances"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "leave_type_id",
            "leave_year",
            name="uq_leave_balance_employee_type_year"
        ),

        CheckConstraint(
            "allocated_days >= 0 AND used_days >= 0 "
            "AND reserved_days >= 0",
            name="non_negative_days"
        ),

        CheckConstraint(
            "used_days + reserved_days <= allocated_days",
            name="valid_leave_balance"
        ),

        CheckConstraint(
            "leave_year BETWEEN 2000 AND 2100",
            name="valid_leave_year"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False
    )

    leave_type_id: Mapped[int] = mapped_column(
        ForeignKey("leave_types.id", ondelete="RESTRICT"),
        nullable=False
    )

    leave_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    allocated_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False
    )

    used_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=Decimal("0.00"),
        server_default="0",
        nullable=False
    )

    reserved_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=Decimal("0.00"),
        server_default="0",
        nullable=False
    )

    available_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        Computed(
            "allocated_days - used_days - reserved_days",
            persisted=True
        )
    )

    employee: Mapped[Employee] = relationship("Employee")

    leave_type: Mapped[LeaveType] = relationship("LeaveType")


class LeaveRequest(TimestampMixin, Base):

    __tablename__ = "leave_requests"

    __table_args__ = (
        ForeignKeyConstraint(
            ["employee_id", "leave_type_id", "leave_year"],
            [
                "leave_balances.employee_id",
                "leave_balances.leave_type_id",
                "leave_balances.leave_year"
            ],
            ondelete="RESTRICT"
        ),

        CheckConstraint(
            "end_date >= start_date",
            name="valid_date_range"
        ),

        CheckConstraint(
            "requested_days > 0 AND "
            "requested_days <= (end_date - start_date + 1)",
            name="valid_requested_days"
        ),

        CheckConstraint(
            "requested_days * 2 = floor(requested_days * 2)",
            name="valid_day_increment"
        ),

        CheckConstraint(
            "EXTRACT(YEAR FROM start_date) = leave_year "
            "AND EXTRACT(YEAR FROM end_date) = leave_year",
            name="consistent_leave_year"
        ),

        CheckConstraint(
            "status IN ('pending', 'approved', "
            "'rejected', 'cancelled')",
            name="valid_status"
        ),

        CheckConstraint(
            "status NOT IN ('approved', 'rejected') OR "
            "(decided_by_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="valid_decision"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        Integer,
        index=True,
        nullable=False
    )

    leave_type_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    leave_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    requested_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False
    )

    reason: Mapped[str | None] = mapped_column(
        String(500)
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
        nullable=False
    )

    decided_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    decision_note: Mapped[str | None] = mapped_column(
        String(500)
    )

    balance: Mapped[LeaveBalance] = relationship(
        "LeaveBalance"
    )

    decided_by: Mapped[User | None] = relationship("User")