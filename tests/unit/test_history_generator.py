from collections import Counter
from datetime import date

from scripts.seed_config import SEED_REFERENCE_DATE

from scripts.history_generator import (
    HISTORY_START,
    build_history,
    date_range,
    is_working_day
)


EMPLOYEES = [
    {
        "employee_id": 1,
        "employee_code": "EMP0001",
        "department_id": 1,
        "department_code": "IT",
        "hire_date": date(2023, 1, 1),
        "employment_type": "full_time"
    },

    {
        "employee_id": 2,
        "employee_code": "EMP0002",
        "department_id": 2,
        "department_code": "OPS",
        "hire_date": date(2026, 12, 7),
        "employment_type": "part_time"
    },

    {
        "employee_id": 3,
        "employee_code": "EMP0003",
        "department_id": 3,
        "department_code": "FIN",
        "hire_date": date(2024, 3, 10),
        "employment_type": "full_time"
    }
]


LEAVE_TYPE_IDS = {
    "AL": 1,
    "SL": 2,
    "CL": 3
}


def generate():

    return build_history(
        EMPLOYEES,
        LEAVE_TYPE_IDS,
        reviewer_id=99
    )


def test_attendance_period_and_uniqueness():

    attendance, _, _ = generate()

    expected = sum(
        (
            SEED_REFERENCE_DATE
            - max(employee["hire_date"], HISTORY_START)
        ).days + 1
        for employee in EMPLOYEES
    )

    assert len(attendance) == expected

    keys = {
        (row["employee_id"], row["work_date"])
        for row in attendance
    }

    assert len(keys) == len(attendance)

    hire_dates = {
        employee["employee_id"]: employee["hire_date"]
        for employee in EMPLOYEES
    }

    assert all(
        row["work_date"] >= hire_dates[row["employee_id"]]
        for row in attendance
    )


def test_leave_balances_reconcile():

    _, balances, requests = generate()

    approved = Counter()
    pending = Counter()

    for request in requests:

        key = (
            request["employee_id"],
            request["leave_type_id"],
            request["leave_year"]
        )

        if request["status"] == "approved":

            approved[key] += request["requested_days"]

        elif request["status"] == "pending":

            pending[key] += request["requested_days"]

            assert (
                request["start_date"]
                > SEED_REFERENCE_DATE
            )

    for balance in balances:

        key = (
            balance["employee_id"],
            balance["leave_type_id"],
            balance["leave_year"]
        )

        assert balance["used_days"] == approved[key]

        assert balance["reserved_days"] == pending[key]

        assert (
            balance["used_days"] + balance["reserved_days"]
            <= balance["allocated_days"]
        )


def test_approved_leave_matches_attendance():

    attendance, _, requests = generate()

    expected_leave_days = set()

    for request in requests:

        if request["status"] == "approved":

            days = [
                day
                for day in date_range(
                    request["start_date"],
                    request["end_date"]
                )
                if is_working_day(day)
            ]

            assert len(days) == request["requested_days"]

            for day in days:

                key = (request["employee_id"], day)

                assert key not in expected_leave_days

                expected_leave_days.add(key)

    actual_leave_days = {
        (row["employee_id"], row["work_date"])
        for row in attendance
        if row["status"] == "leave"
    }

    assert actual_leave_days == expected_leave_days


def test_attendance_status_consistency():

    attendance, _, _ = generate()

    for row in attendance:

        if row["status"] in ("holiday", "weekly_off"):

            assert row["scheduled_minutes"] == 0

        else:

            assert row["scheduled_minutes"] > 0

        if row["status"] in (
            "absent", "leave", "holiday", "weekly_off"
        ):

            assert row["worked_minutes"] == 0

            assert row["check_in"] is None

            assert row["check_out"] is None

        else:

            assert row["worked_minutes"] > 0

            assert row["check_out"] >= row["check_in"]


def test_reproducible_workforce_history():

    assert generate() == generate()