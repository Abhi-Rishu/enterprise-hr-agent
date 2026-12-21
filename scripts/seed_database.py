from collections import Counter
from datetime import date, timedelta
from random import Random

from faker import Faker

from sqlalchemy import (
    bindparam,
    create_engine,
    func,
    insert,
    select,
    text,
    update
)

from sqlalchemy.pool import NullPool

from backend.migration_config import get_migration_url

from backend.app.models import (
    Department,
    Employee,
    Role,
    Permission,
    role_permissions
)

from scripts.seed_config import (
    RANDOM_SEED,
    SEED_REFERENCE_DATE,
    COMPANY_EMAIL_DOMAIN,
    DEPARTMENTS,
    ROLES,
    PERMISSIONS,
    ROLE_PERMISSIONS
)


# ==========================================================
# Reproducible random dates
# ==========================================================

def random_date(rng, start, end):

    number_of_days = (end - start).days

    return start + timedelta(
        days=rng.randint(0, number_of_days)
    )


# ==========================================================
# Build synthetic employee records
# ==========================================================

def build_employees(department_ids):

    fake = Faker("en_IN")
    fake.seed_instance(RANDOM_SEED)

    rng = Random(RANDOM_SEED)

    employees = []
    manager_map = {}

    employee_number = 0

    def add_employee(
        department_code,
        job_title,
        hire_date,
        manager_code=None,
        employment_type="full_time"
    ):

        nonlocal employee_number

        employee_number += 1

        code = f"EMP{employee_number:04d}"

        employees.append({
            "employee_code": code,
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
            "work_email": (
                f"{code.lower()}@{COMPANY_EMAIL_DOMAIN}"
            ),
            "job_title": job_title,
            "department_id": department_ids[
                department_code
            ],
            "hire_date": hire_date,
            "employment_type": employment_type,
            "status": "active"
        })

        manager_map[code] = manager_code

        return code

    for department_code, config in DEPARTMENTS.items():

        employee_count = config["count"]

        head_code = add_employee(
            department_code=department_code,
            job_title=f"Head of {config['name']}",
            hire_date=random_date(
                rng,
                date(2014, 1, 1),
                date(2018, 12, 31)
            )
        )

        team_lead_count = max(
            1,
            (employee_count - 1) // 12
        )

        lead_codes = []

        for _ in range(team_lead_count):

            code = add_employee(
                department_code=department_code,
                job_title=f"{department_code} Team Lead",
                hire_date=random_date(
                    rng,
                    date(2019, 1, 1),
                    date(2021, 12, 31)
                ),
                manager_code=head_code
            )

            lead_codes.append(code)

        remaining_count = (
            employee_count - 1 - team_lead_count
        )

        for index in range(remaining_count):

            employment_type = rng.choices(
                [
                    "full_time",
                    "contract",
                    "part_time"
                ],
                weights=[90, 7, 3],
                k=1
            )[0]

            add_employee(
                department_code=department_code,
                job_title=rng.choice(config["jobs"]),
                hire_date=random_date(
                    rng,
                    date(2022, 1, 1),
                    SEED_REFERENCE_DATE - timedelta(days=14)
                ),
                manager_code=lead_codes[
                    index % len(lead_codes)
                ],
                employment_type=employment_type
            )

    return employees, manager_map


# ==========================================================
# Bulk insert and retrieve database IDs
# ==========================================================

def insert_and_map(
    connection,
    table,
    records,
    key_name
):

    connection.execute(
        insert(table),
        records
    )

    rows = connection.execute(
        select(
            table.c[key_name],
            table.c.id
        )
    ).all()

    return {
        key: record_id
        for key, record_id in rows
    }


# ==========================================================
# Verify seeded master data
# ==========================================================

def verify_company(connection):

    employee_codes = set(
        connection.execute(
            select(Employee.employee_code)
        ).scalars()
    )

    expected_codes = {
        f"EMP{i:04d}"
        for i in range(1, 1001)
    }

    if employee_codes != expected_codes:

        raise RuntimeError(
            "Employee dataset does not match expected seed records."
        )

    actual_distribution = dict(
        connection.execute(
            select(
                Department.code,
                func.count(Employee.id)
            )
            .join(
                Employee,
                Employee.department_id == Department.id
            )
            .group_by(Department.code)
        ).all()
    )

    expected_distribution = {
        code: config["count"]
        for code, config in DEPARTMENTS.items()
    }

    if actual_distribution != expected_distribution:

        raise RuntimeError(
            "Department employee distribution is incorrect."
        )

    role_names = set(
        connection.execute(
            select(Role.name)
        ).scalars()
    )

    permission_codes = set(
        connection.execute(
            select(Permission.code)
        ).scalars()
    )

    if not set(ROLES).issubset(role_names):

        raise RuntimeError("Required roles are missing.")

    if not set(PERMISSIONS).issubset(permission_codes):

        raise RuntimeError("Required permissions are missing.")

    actual_assignments = set(
        connection.execute(
            select(
                Role.name,
                Permission.code
            )
            .select_from(role_permissions)
            .join(
                Role,
                Role.id == role_permissions.c.role_id
            )
            .join(
                Permission,
                Permission.id ==
                role_permissions.c.permission_id
            )
        ).all()
    )

    required_assignments = {
        (role_name, permission_code)
        for role_name, permissions in ROLE_PERMISSIONS.items()
        for permission_code in permissions
    }

    if not required_assignments.issubset(
        actual_assignments
    ):

        raise RuntimeError(
            "Required role permissions are missing."
        )


# ==========================================================
# Seed the company
# ==========================================================

def seed_company():

    url = get_migration_url()

    if (
        url.host not in ("127.0.0.1", "localhost")
        or url.database != "workforceiq"
        or url.port != 5433
    ):

        raise RuntimeError(
            "Seeding is restricted to the local development database."
        )

    seed_engine = create_engine(
        url,
        poolclass=NullPool
    )

    status = "Company master data created successfully."

    try:

        with seed_engine.begin() as connection:

            # Prevent concurrent seed operations
            connection.execute(
                text("SELECT pg_advisory_xact_lock(41001)")
            )

            employee_count = connection.execute(
                select(func.count())
                .select_from(Employee.__table__)
            ).scalar_one()

            if employee_count > 0:

                verify_company(connection)

                status = (
                    "Company dataset already exists. "
                    "No changes made."
                )

            else:

                initial_tables = [
                    Department.__table__,
                    Role.__table__,
                    Permission.__table__,
                    role_permissions
                ]

                for table in initial_tables:

                    count = connection.execute(
                        select(func.count())
                        .select_from(table)
                    ).scalar_one()

                    if count > 0:

                        raise RuntimeError(
                            f"Table {table.name} already contains "
                            "data. Seeding cancelled."
                        )

                # Seed departments
                department_records = [
                    {
                        "code": code,
                        "name": config["name"],
                        "is_active": True
                    }
                    for code, config in DEPARTMENTS.items()
                ]

                department_ids = insert_and_map(
                    connection,
                    Department.__table__,
                    department_records,
                    "code"
                )

                # Seed roles
                role_records = [
                    {
                        "name": name,
                        "description": description
                    }
                    for name, description in ROLES.items()
                ]

                role_ids = insert_and_map(
                    connection,
                    Role.__table__,
                    role_records,
                    "name"
                )

                # Seed permissions
                permission_records = [
                    {
                        "code": code,
                        "description": description
                    }
                    for code, description in PERMISSIONS.items()
                ]

                permission_ids = insert_and_map(
                    connection,
                    Permission.__table__,
                    permission_records,
                    "code"
                )

                # Assign permissions to roles
                assignments = [
                    {
                        "role_id": role_ids[role_name],
                        "permission_id": permission_ids[code]
                    }
                    for role_name, permissions
                    in ROLE_PERMISSIONS.items()
                    for code in sorted(permissions)
                ]

                connection.execute(
                    insert(role_permissions),
                    assignments
                )

                # Generate employees
                employees, manager_map = build_employees(
                    department_ids
                )

                employee_ids = insert_and_map(
                    connection,
                    Employee.__table__,
                    employees,
                    "employee_code"
                )

                # Assign reporting managers
                manager_updates = [
                    {
                        "target_employee_id":
                            employee_ids[employee_code],

                        "target_manager_id":
                            employee_ids[manager_code]
                    }
                    for employee_code, manager_code
                    in manager_map.items()
                    if manager_code is not None
                ]

                manager_statement = (
                    update(Employee.__table__)
                    .where(
                        Employee.__table__.c.id ==
                        bindparam("target_employee_id")
                    )
                    .values(
                        manager_id=bindparam(
                            "target_manager_id"
                        )
                    )
                )

                connection.execute(
                    manager_statement,
                    manager_updates
                )

                verify_company(connection)

        print(status)

        print(f"Departments: {len(DEPARTMENTS)}")
        print("Employees: 1000")
        print(f"Roles: {len(ROLES)}")
        print(f"Permissions: {len(PERMISSIONS)}")

        print(
            "Role-permission assignments:",
            sum(
                len(permissions)
                for permissions in ROLE_PERMISSIONS.values()
            )
        )

    finally:

        seed_engine.dispose()


if __name__ == "__main__":

    seed_company()