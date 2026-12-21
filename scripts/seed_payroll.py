from sqlalchemy import (
    create_engine,
    func,
    or_,
    select,
    text
)

from sqlalchemy.pool import NullPool

from backend.migration_config import get_migration_url

from backend.app.models import (
    Employee,
    Department,
    SalaryStructure,
    Payroll
)

from scripts.seed_database import verify_company

from scripts.seed_workforce_history import insert_batches

from scripts.payroll_generator import (
    build_salary_structures,
    build_payroll_records,
    completed_payroll_months,
    month_end
)


def load_employees(connection):

    statement = (
        select(
            Employee.id.label("employee_id"),
            Employee.employee_code,
            Employee.department_id,
            Employee.hire_date,
            Employee.employment_type,
            Employee.job_title,
            Department.code.label("department_code")
        )
        .join(
            Department,
            Employee.department_id == Department.id
        )
        .order_by(Employee.employee_code)
    )

    return [
        dict(row)
        for row in connection.execute(
            statement
        ).mappings()
    ]


def verify_payroll(connection, employees):

    salary_employee_ids = connection.execute(
        select(SalaryStructure.employee_id)
    ).scalars().all()

    expected_employee_ids = {
        employee["employee_id"]
        for employee in employees
    }

    if (
        len(salary_employee_ids) != len(employees)
        or set(salary_employee_ids) != expected_employee_ids
    ):

        raise RuntimeError(
            "Salary structure coverage validation failed."
        )

    expected_payroll_counts = {
        month: sum(
            employee["hire_date"] <= month_end(month)
            for employee in employees
        )
        for month in completed_payroll_months()
    }

    actual_payroll_counts = dict(
        connection.execute(
            select(
                Payroll.payroll_month,
                func.count(Payroll.id)
            )
            .group_by(Payroll.payroll_month)
        ).all()
    )

    if actual_payroll_counts != expected_payroll_counts:

        raise RuntimeError(
            "Monthly payroll record counts are incorrect."
        )

    invalid_payroll = connection.execute(
        select(func.count())
        .select_from(Payroll.__table__)
        .where(
            or_(
                Payroll.net_pay != (
                    Payroll.gross_pay - Payroll.deductions
                ),

                Payroll.status != "paid",

                Payroll.paid_on.is_(None)
            )
        )
    ).scalar_one()

    if invalid_payroll != 0:

        raise RuntimeError(
            "Payroll calculation validation failed."
        )

    totals = connection.execute(
        select(
            func.coalesce(
                func.sum(Payroll.gross_pay),
                0
            ),

            func.coalesce(
                func.sum(Payroll.deductions),
                0
            ),

            func.coalesce(
                func.sum(Payroll.net_pay),
                0
            )
        )
    ).one()

    print("Payroll verification successful.")

    print(
        "Salary structures:",
        len(salary_employee_ids)
    )

    print(
        "Payroll records:",
        sum(actual_payroll_counts.values())
    )

    for month, count in sorted(
        actual_payroll_counts.items()
    ):

        print(f"{month}: {count} records")

    print(f"Total gross payroll: INR {totals[0]:,.2f}")

    print(f"Total deductions: INR {totals[1]:,.2f}")

    print(f"Total net payroll: INR {totals[2]:,.2f}")


def seed_payroll():

    url = get_migration_url()

    if (
        url.host not in ("127.0.0.1", "localhost")
        or url.database != "workforceiq"
        or url.port != 5433
    ):

        raise RuntimeError(
            "Payroll seeding is restricted to the local database."
        )

    seed_engine = create_engine(
        url,
        poolclass=NullPool
    )

    try:

        with seed_engine.begin() as connection:

            connection.execute(
                text("SELECT pg_advisory_xact_lock(41001)")
            )

            verify_company(connection)

            employees = load_employees(connection)

            existing_salary_count = connection.execute(
                select(func.count())
                .select_from(SalaryStructure.__table__)
            ).scalar_one()

            existing_payroll_count = connection.execute(
                select(func.count())
                .select_from(Payroll.__table__)
            ).scalar_one()

            if existing_salary_count or existing_payroll_count:

                verify_payroll(
                    connection,
                    employees
                )

                print(
                    "Payroll dataset already exists. "
                    "No changes made."
                )

                return

            print("Generating salary structures...")

            salary_records = build_salary_structures(
                employees
            )

            insert_batches(
                connection,
                SalaryStructure.__table__,
                salary_records
            )

            salary_structure_ids = dict(
                connection.execute(
                    select(
                        SalaryStructure.employee_id,
                        SalaryStructure.id
                    )
                ).all()
            )

            print("Generating monthly payroll...")

            payroll_records = build_payroll_records(
                employees,
                salary_records,
                salary_structure_ids
            )

            insert_batches(
                connection,
                Payroll.__table__,
                payroll_records
            )

            verify_payroll(
                connection,
                employees
            )

        print("Payroll data committed successfully.")

    finally:

        seed_engine.dispose()


if __name__ == "__main__":

    seed_payroll()