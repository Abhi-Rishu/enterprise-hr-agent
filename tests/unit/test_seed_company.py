from collections import Counter

from scripts.seed_config import (
    DEPARTMENTS,
    PERMISSIONS,
    ROLE_PERMISSIONS
)

from scripts.seed_database import build_employees


DEPARTMENT_IDS = {
    code: index
    for index, code in enumerate(DEPARTMENTS, start=1)
}


def test_employee_distribution():

    employees, _ = build_employees(
        DEPARTMENT_IDS
    )

    assert len(employees) == 1000

    actual = Counter(
        employee["department_id"]
        for employee in employees
    )

    expected = {
        DEPARTMENT_IDS[code]: config["count"]
        for code, config in DEPARTMENTS.items()
    }

    assert actual == expected


def test_unique_employee_codes_and_emails():

    employees, _ = build_employees(
        DEPARTMENT_IDS
    )

    codes = {
        employee["employee_code"]
        for employee in employees
    }

    emails = {
        employee["work_email"]
        for employee in employees
    }

    assert len(codes) == 1000

    assert len(emails) == 1000


def test_reporting_hierarchy():

    employees, managers = build_employees(
        DEPARTMENT_IDS
    )

    employee_map = {
        employee["employee_code"]: employee
        for employee in employees
    }

    roots = [
        code
        for code, manager in managers.items()
        if manager is None
    ]

    assert len(roots) == 8

    for code, manager in managers.items():

        if manager is None:
            continue

        assert code != manager

        assert manager in employee_map

        assert (
            employee_map[code]["department_id"]
            == employee_map[manager]["department_id"]
        )

        assert (
            employee_map[manager]["hire_date"]
            <= employee_map[code]["hire_date"]
        )

        # Detect reporting cycles
        visited = {code}
        current = manager

        while current is not None:

            assert current not in visited

            visited.add(current)

            current = managers[current]


def test_reproducible_generation():

    first = build_employees(DEPARTMENT_IDS)

    second = build_employees(DEPARTMENT_IDS)

    assert first == second


def test_role_permission_boundaries():

    assert (
        "payroll:read:all"
        not in ROLE_PERMISSIONS["employee"]
    )

    assert (
        "payroll:read:all"
        not in ROLE_PERMISSIONS["admin"]
    )

    assert (
        "payroll:read:all"
        in ROLE_PERMISSIONS["hr_manager"]
    )

    assert (
        "leave:approve"
        not in ROLE_PERMISSIONS["employee"]
    )

    for permissions in ROLE_PERMISSIONS.values():

        assert permissions.issubset(
            set(PERMISSIONS)
        )