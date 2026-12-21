from getpass import getpass

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from backend.app.core.security import hash_password
from backend.app.models import Department, Employee, Role, User
from backend.migration_config import get_migration_url


def prompt_password(email: str) -> str:

    print(f"\nSet password for {email}")

    while True:

        password = getpass("Password: ")
        confirmation = getpass("Confirm password: ")

        if password != confirmation:
            print("Passwords do not match.")
            continue

        if len(password) < 15:
            print("Use at least 15 characters.")
            continue

        if len(password.encode("utf-8")) > 1024:
            print("Password is too long.")
            continue

        return password


def main():

    url = make_url(get_migration_url())

    if (
        url.host not in {"localhost", "127.0.0.1"}
        or url.database != "workforceiq"
        or url.port != 5433
    ):
        raise RuntimeError(
            "Demo account creation is restricted "
            "to the local development database."
        )

    engine = create_engine(
        url,
        poolclass=NullPool,
    )

    created_accounts = []

    try:

        with engine.begin() as connection:

            role_ids = dict(
                connection.execute(
                    select(Role.name, Role.id)
                ).all()
            )

            employee = connection.execute(
                select(
                    Employee.id,
                    Employee.work_email,
                ).where(
                    Employee.employee_code == "EMP0101"
                )
            ).one()

            hr_manager = connection.execute(
                select(
                    Employee.id,
                    Employee.work_email,
                )
                .join(
                    Department,
                    Employee.department_id == Department.id,
                )
                .where(
                    Department.code == "HR",
                    Employee.manager_id.is_(None),
                )
            ).one()

            accounts = [
                (
                    employee.work_email,
                    "employee",
                    employee.id,
                ),
                (
                    hr_manager.work_email,
                    "hr_manager",
                    hr_manager.id,
                ),
                (
                    "admin@vertex.example",
                    "admin",
                    None,
                ),
            ]

            for email, role, employee_id in accounts:

                email = email.strip().lower()

                existing = connection.execute(
                    select(
                        User.id,
                        User.role_id,
                        User.employee_id,
                        User.is_active,
                    ).where(User.email == email)
                ).one_or_none()

                if existing is not None:

                    if (
                        existing.role_id != role_ids[role]
                        or existing.employee_id != employee_id
                        or not existing.is_active
                    ):
                        raise RuntimeError(
                            f"Existing account conflict: {email}"
                        )

                    print(f"Already exists: {email}")
                    continue

                password = prompt_password(email)

                connection.execute(
                    User.__table__.insert().inline().values(
                        email=email,
                        password_hash=hash_password(password),
                        role_id=role_ids[role],
                        employee_id=employee_id,
                        is_active=True,
                    )
                )

                created_accounts.append((email, role))

        for email, role in created_accounts:
            print(f"Created: {email} | Role: {role}")

        print("\nDemo account setup completed.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()