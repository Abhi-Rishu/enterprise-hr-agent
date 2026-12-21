from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.employee import Employee
from backend.app.models.department import Department


class SalaryStructure(TimestampMixin, Base):

    __tablename__ = "salary_structures"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "effective_from",
            name="uq_salary_employee_effective_date"
        ),

        UniqueConstraint(
            "id",
            "employee_id",
            name="uq_salary_id_employee"
        ),

        CheckConstraint(
            "basic_salary >= 0 AND hra >= 0 "
            "AND other_allowances >= 0",
            name="non_negative_salary"
        ),

        CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name="valid_effective_dates"
        ),

        CheckConstraint(
            "currency = 'INR'",
            name="valid_currency"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        index=True,
        nullable=False
    )

    basic_salary: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    hra: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    other_allowances: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    monthly_gross: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        Computed(
            "basic_salary + hra + other_allowances",
            persisted=True
        )
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        server_default="INR",
        nullable=False
    )

    effective_from: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    effective_to: Mapped[date | None] = mapped_column(Date)

    employee: Mapped[Employee] = relationship("Employee")


class Payroll(TimestampMixin, Base):

    __tablename__ = "payroll"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "payroll_month",
            name="uq_payroll_employee_month"
        ),

        ForeignKeyConstraint(
            ["salary_structure_id", "employee_id"],
            ["salary_structures.id", "salary_structures.employee_id"],
            ondelete="RESTRICT"
        ),

        CheckConstraint(
            "gross_pay >= 0 AND deductions >= 0 "
            "AND deductions <= gross_pay",
            name="valid_payroll_amounts"
        ),

        CheckConstraint(
            "EXTRACT(DAY FROM payroll_month) = 1",
            name="valid_payroll_month"
        ),

        CheckConstraint(
            "status IN ('draft', 'processed', 'paid', 'void')",
            name="valid_status"
        ),

        CheckConstraint(
            "status <> 'paid' OR paid_on IS NOT NULL",
            name="valid_payment_date"
        ),

        CheckConstraint(
            "currency = 'INR'",
            name="valid_currency"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False
    )

    salary_structure_id: Mapped[int] = mapped_column(
        nullable=False
    )

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False
    )

    payroll_month: Mapped[date] = mapped_column(
        Date,
        index=True,
        nullable=False
    )

    gross_pay: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False
    )

    deductions: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        server_default="0",
        nullable=False
    )

    net_pay: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        Computed(
            "gross_pay - deductions",
            persisted=True
        )
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        server_default="INR",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        server_default="draft",
        nullable=False
    )

    paid_on: Mapped[date | None] = mapped_column(Date)

    salary_structure: Mapped[SalaryStructure] = relationship(
        "SalaryStructure"
    )

    department: Mapped[Department] = relationship("Department")