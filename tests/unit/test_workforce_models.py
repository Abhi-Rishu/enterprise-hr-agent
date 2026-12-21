from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateTable

from backend.app.db.base import Base

from backend.app.models import (
    Attendance,
    LeaveBalance,
    LeaveRequest,
    Payroll
)


WORKFORCE_TABLES = {
    "attendance",
    "leave_types",
    "leave_balances",
    "leave_requests",
    "salary_structures",
    "payroll"
}


def has_unique_constraint(table, columns):

    return any(
        isinstance(constraint, UniqueConstraint)
        and set(constraint.columns.keys()) == set(columns)
        for constraint in table.constraints
    )


def test_workforce_models_registered():

    configure_mappers()

    assert WORKFORCE_TABLES.issubset(Base.metadata.tables)


def test_attendance_unique_daily_record():

    assert has_unique_constraint(
        Attendance.__table__,
        ["employee_id", "work_date"]
    )


def test_leave_balance_generated_column():

    column = LeaveBalance.__table__.c.available_days

    assert column.computed is not None
    assert column.computed.persisted is True


def test_leave_request_balance_foreign_key():

    assert any(
        set(constraint.column_keys)
        == {"employee_id", "leave_type_id", "leave_year"}

        for constraint in
        LeaveRequest.__table__.foreign_key_constraints
    )


def test_payroll_monthly_record():

    assert has_unique_constraint(
        Payroll.__table__,
        ["employee_id", "payroll_month"]
    )

    assert Payroll.__table__.c.net_pay.computed is not None


def test_payroll_salary_structure_employee_fk():

    assert any(
        set(constraint.column_keys)
        == {"salary_structure_id", "employee_id"}

        for constraint in
        Payroll.__table__.foreign_key_constraints
    )


def test_workforce_postgresql_ddl_compilation():

    for table_name in WORKFORCE_TABLES:

        table = Base.metadata.tables[table_name]

        ddl = str(
            CreateTable(table).compile(
                dialect=postgresql.dialect()
            )
        )

        assert "CREATE TABLE" in ddl