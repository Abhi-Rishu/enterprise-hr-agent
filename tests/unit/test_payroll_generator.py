from datetime import date
from decimal import Decimal

from scripts.payroll_generator import (
    money,
    completed_payroll_months,
    build_salary_structures,
    build_payroll_records
)


EMPLOYEES = [
    {
        "employee_id": 1,
        "employee_code": "EMP0001",
        "department_id": 1,
        "department_code": "IT",
        "hire_date": date(2024, 1, 1),
        "employment_type": "full_time",
        "job_title": "Software Engineer"
    },

    {
        "employee_id": 2,
        "employee_code": "EMP0002",
        "department_id": 2,
        "department_code": "FIN",
        "hire_date": date(2026, 10, 15),
        "employment_type": "full_time",
        "job_title": "Accountant"
    },

    {
        "employee_id": 3,
        "employee_code": "EMP0003",
        "department_id": 3,
        "department_code": "HR",
        "hire_date": date(2026, 12, 2),
        "employment_type": "part_time",
        "job_title": "HR Executive"
    }
]


SALARY_STRUCTURE_IDS = {
    1: 101,
    2: 102,
    3: 103
}


def generate():

    salaries = build_salary_structures(EMPLOYEES)

    payroll = build_payroll_records(
        EMPLOYEES,
        salaries,
        SALARY_STRUCTURE_IDS
    )

    return salaries, payroll


def test_completed_payroll_months():

    assert completed_payroll_months() == [
        date(2026, 9, 1),
        date(2026, 10, 1),
        date(2026, 11, 1)
    ]


def test_salary_structure_coverage():

    salaries, _ = generate()

    assert len(salaries) == 3

    assert {
        salary["employee_id"]
        for salary in salaries
    } == {1, 2, 3}

    for salary in salaries:

        assert salary["basic_salary"] > 0

        assert salary["hra"] >= 0

        assert salary["other_allowances"] >= 0


def test_payroll_ownership_and_valid_amounts():

    _, payroll = generate()

    for record in payroll:

        employee_id = record["employee_id"]

        assert (
            record["salary_structure_id"]
            == SALARY_STRUCTURE_IDS[employee_id]
        )

        assert record["gross_pay"] >= 0

        assert (
            Decimal("0")
            <= record["deductions"]
            <= record["gross_pay"]
        )


def test_no_pre_hire_payroll_and_proration():

    salaries, payroll = generate()

    assert len(payroll) == 5

    assert not any(
        record["employee_id"] == 3
        for record in payroll
    )

    employee_two_salary = next(
        salary for salary in salaries
        if salary["employee_id"] == 2
    )

    monthly_gross = (
        employee_two_salary["basic_salary"]
        + employee_two_salary["hra"]
        + employee_two_salary["other_allowances"]
    )

    october_payroll = next(
        record for record in payroll
        if record["employee_id"] == 2
        and record["payroll_month"] == date(2026, 10, 1)
    )

    expected = money(
        monthly_gross
        * Decimal(17)
        / Decimal(31)
    )

    assert october_payroll["gross_pay"] == expected


def test_reproducible_payroll_generation():

    assert generate() == generate()