from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from random import Random

from scripts.seed_config import (
    RANDOM_SEED,
    SEED_REFERENCE_DATE
)


SALARY_RANGES = {
    "IT": (42000, 90000),
    "OPS": (24000, 48000),
    "SALES": (28000, 60000),
    "CS": (22000, 42000),
    "FIN": (30000, 70000),
    "MKT": (30000, 65000),
    "HR": (27000, 55000),
    "ADMIN": (20000, 38000)
}


def money(value):

    return Decimal(value).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def month_end(month):

    last_day = monthrange(
        month.year,
        month.month
    )[1]

    return date(
        month.year,
        month.month,
        last_day
    )


def completed_payroll_months():

    current_month = SEED_REFERENCE_DATE.replace(day=1)

    months = []

    for _ in range(3):

        previous_month = (
            current_month - timedelta(days=1)
        ).replace(day=1)

        months.append(previous_month)

        current_month = previous_month

    return sorted(months)


# ==========================================================
# Generate salary structures
# ==========================================================

def build_salary_structures(employees):

    rng = Random(RANDOM_SEED + 2)

    salary_records = []

    for employee in sorted(
        employees,
        key=lambda item: item["employee_code"]
    ):

        department = employee["department_code"]

        minimum, maximum = SALARY_RANGES[department]

        monthly_salary = Decimal(
            rng.randrange(
                minimum,
                maximum + 1,
                500
            )
        )

        job_title = employee["job_title"]

        # Seniority adjustment
        if job_title.startswith("Head of"):

            monthly_salary *= Decimal("2.50")

        elif job_title.endswith("Team Lead"):

            monthly_salary *= Decimal("1.55")

        # Employment type adjustment
        if employee["employment_type"] == "part_time":

            monthly_salary *= Decimal("0.55")

        elif employee["employment_type"] == "contract":

            monthly_salary *= Decimal("0.90")

        monthly_salary = money(monthly_salary)

        basic_salary = money(
            monthly_salary * Decimal("0.50")
        )

        hra = money(
            monthly_salary * Decimal("0.25")
        )

        other_allowances = money(
            monthly_salary - basic_salary - hra
        )

        salary_records.append({
            "employee_id": employee["employee_id"],
            "basic_salary": basic_salary,
            "hra": hra,
            "other_allowances": other_allowances,
            "currency": "INR",
            "effective_from": employee["hire_date"],
            "effective_to": None
        })

    return salary_records


# ==========================================================
# Generate historical payroll
# ==========================================================

def build_payroll_records(
    employees,
    salary_records,
    salary_structure_ids
):

    rng = Random(RANDOM_SEED + 3)

    salary_map = {
        record["employee_id"]: record
        for record in salary_records
    }

    payroll_records = []

    for employee in sorted(
        employees,
        key=lambda item: item["employee_code"]
    ):

        employee_id = employee["employee_id"]

        salary = salary_map[employee_id]

        monthly_gross = (
            salary["basic_salary"]
            + salary["hra"]
            + salary["other_allowances"]
        )

        for payroll_month in completed_payroll_months():

            last_day = month_end(payroll_month)

            # No salary before employment
            if employee["hire_date"] > last_day:

                continue

            employment_start = max(
                employee["hire_date"],
                payroll_month
            )

            employed_days = (
                last_day - employment_start
            ).days + 1

            calendar_days = (
                last_day - payroll_month
            ).days + 1

            # Prorate salary for joining month
            gross_pay = money(
                monthly_gross
                * Decimal(employed_days)
                / Decimal(calendar_days)
            )

            # Fictional, non-statutory deductions
            deduction_rate = (
                Decimal(rng.randint(5, 12))
                / Decimal(100)
            )

            deductions = money(
                gross_pay * deduction_rate
            )

            paid_on = last_day + timedelta(days=5)

            payroll_records.append({
                "employee_id": employee_id,
                "salary_structure_id":
                    salary_structure_ids[employee_id],
                "department_id": employee["department_id"],
                "payroll_month": payroll_month,
                "gross_pay": gross_pay,
                "deductions": deductions,
                "currency": "INR",
                "status": "paid",
                "paid_on": paid_on
            })

    return payroll_records