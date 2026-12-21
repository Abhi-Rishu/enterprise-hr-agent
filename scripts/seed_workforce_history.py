from decimal import Decimal

from sqlalchemy import (
    create_engine,
    func,
    insert,
    select,
    text
)

from sqlalchemy.pool import NullPool

from backend.migration_config import get_migration_url

from backend.app.models import (
    Attendance,
    Department,
    Employee,
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    Role,
    User
)

from scripts.seed_database import verify_company

from scripts.seed_config import SEED_REFERENCE_DATE

from scripts.history_generator import (
    HISTORY_START,
    LEAVE_TYPES,
    build_history
)


BATCH_SIZE = 500


def insert_batches(connection, table, records):

    total = len(records)

    for start in range(0, total, BATCH_SIZE):

        batch = records[start:start + BATCH_SIZE]

        connection.execute(
            insert(table).values(batch)
        )

    print(f"{table.name}: {total} records inserted")


def load_employees(connection):

    statement = (
        select(
            Employee.id.label("employee_id"),
            Employee.employee_code,
            Employee.department_id,
            Department.code.label("department_code"),
            Employee.hire_date,
            Employee.employment_type
        )
        .join(
            Department,
            Employee.department_id == Department.id
        )
        .order_by(Employee.employee_code)
    )

    return [
        dict(record)
        for record in connection.execute(
            statement
        ).mappings()
    ]


def create_historical_reviewer(connection):

    role_id = connection.execute(
        select(Role.id)
        .where(Role.name == "hr_manager")
    ).scalar_one()

    return connection.execute(
        insert(User.__table__)
        .values(
            email="historical.reviewer@vertex.example",
            password_hash="!disabled-historical-account",
            role_id=role_id,
            employee_id=None,
            is_active=False
        )
        .returning(User.id)
    ).scalar_one()


def verify_history(connection, employees):

    expected_attendance = sum(
        max(
            0,
            (
                SEED_REFERENCE_DATE
                - max(
                    employee["hire_date"],
                    HISTORY_START
                )
            ).days + 1
        )
        for employee in employees
    )

    attendance_count = connection.execute(
        select(func.count())
        .select_from(Attendance.__table__)
    ).scalar_one()

    balance_count = connection.execute(
        select(func.count())
        .select_from(LeaveBalance.__table__)
    ).scalar_one()

    leave_type_count = connection.execute(
        select(func.count())
        .select_from(LeaveType.__table__)
    ).scalar_one()

    if attendance_count != expected_attendance:

        raise RuntimeError(
            "Attendance count validation failed."
        )

    if balance_count != len(employees) * len(LEAVE_TYPES):

        raise RuntimeError(
            "Leave balance count validation failed."
        )

    if leave_type_count != len(LEAVE_TYPES):

        raise RuntimeError(
            "Leave type validation failed."
        )

    mismatches = connection.execute(
        text(
            """
            SELECT COUNT(*)
            FROM leave_balances lb

            LEFT JOIN (
                SELECT
                    employee_id,
                    leave_type_id,
                    leave_year,

                    SUM(requested_days)
                    FILTER (WHERE status = 'approved')
                    AS approved_days,

                    SUM(requested_days)
                    FILTER (WHERE status = 'pending')
                    AS pending_days

                FROM leave_requests

                GROUP BY
                    employee_id,
                    leave_type_id,
                    leave_year

            ) lr USING (
                employee_id,
                leave_type_id,
                leave_year
            )

            WHERE lb.used_days
                <> COALESCE(lr.approved_days, 0)

            OR lb.reserved_days
                <> COALESCE(lr.pending_days, 0)
            """
        )
    ).scalar_one()

    if mismatches != 0:

        raise RuntimeError(
            "Leave request and balance reconciliation failed."
        )

    approved_days = connection.execute(
        select(
            func.coalesce(
                func.sum(LeaveRequest.requested_days),
                0
            )
        )
        .where(LeaveRequest.status == "approved")
    ).scalar_one()

    attendance_leave_days = connection.execute(
        select(func.count())
        .select_from(Attendance.__table__)
        .where(Attendance.status == "leave")
    ).scalar_one()

    if approved_days != attendance_leave_days:

        raise RuntimeError(
            "Approved leave and attendance reconciliation failed."
        )

    print("Workforce history verification successful.")
    print(f"Attendance records: {attendance_count}")
    print(f"Leave balances: {balance_count}")

    requests = connection.execute(
        select(func.count())
        .select_from(LeaveRequest.__table__)
    ).scalar_one()

    print(f"Leave requests: {requests}")


def seed_workforce_history():

    url = get_migration_url()

    if (
        url.host not in ("127.0.0.1", "localhost")
        or url.database != "workforceiq"
        or url.port != 5433
    ):

        raise RuntimeError(
            "History seeding is restricted to the local database."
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

            history_tables = [
                Attendance.__table__,
                LeaveType.__table__,
                LeaveBalance.__table__,
                LeaveRequest.__table__
            ]

            counts = {
                table.name: connection.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()
                for table in history_tables
            }

            if any(counts.values()):

                verify_history(
                    connection,
                    employees
                )

                print(
                    "Workforce history already exists. "
                    "No changes made."
                )

                return

            reviewer_id = create_historical_reviewer(
                connection
            )

            leave_type_records = [
                {
                    "code": code,
                    "name": config["name"],
                    "annual_entitlement": Decimal(
                        config["entitlement"]
                    ),
                    "is_paid": True,
                    "is_active": True
                }
                for code, config in LEAVE_TYPES.items()
            ]

            connection.execute(
                insert(LeaveType.__table__),
                leave_type_records
            )

            leave_type_ids = dict(
                connection.execute(
                    select(LeaveType.code, LeaveType.id)
                ).all()
            )

            print("Generating synthetic workforce history...")

            attendance, balances, requests = build_history(
                employees,
                leave_type_ids,
                reviewer_id
            )

            # Balances must exist before leave requests
            insert_batches(
                connection,
                LeaveBalance.__table__,
                balances
            )

            insert_batches(
                connection,
                LeaveRequest.__table__,
                requests
            )

            insert_batches(
                connection,
                Attendance.__table__,
                attendance
            )

            verify_history(
                connection,
                employees
            )

        print("Workforce history committed successfully.")

    finally:

        seed_engine.dispose()


if __name__ == "__main__":

    seed_workforce_history()