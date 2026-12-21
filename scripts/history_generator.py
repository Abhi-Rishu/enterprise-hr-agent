from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from random import Random

from scripts.seed_config import (
    RANDOM_SEED,
    SEED_REFERENCE_DATE
)


HISTORY_DAYS = 90

HISTORY_START = (
    SEED_REFERENCE_DATE
    - timedelta(days=HISTORY_DAYS - 1)
)

IST = timezone(timedelta(hours=5, minutes=30))

LEAVE_YEAR = SEED_REFERENCE_DATE.year


LEAVE_TYPES = {
    "AL": {
        "name": "Annual Leave",
        "entitlement": 18,
        "history_limit": 4
    },

    "SL": {
        "name": "Sick Leave",
        "entitlement": 8,
        "history_limit": 2
    },

    "CL": {
        "name": "Casual Leave",
        "entitlement": 6,
        "history_limit": 2
    }
}


# Fictional company holiday calendar
HOLIDAYS = {
    date(2026, 10, 2),
    date(2026, 11, 9),
    date(2026, 11, 10),
    date(2026, 12, 25)
}


ABSENCE_RATES = {
    "IT": 0.025,
    "OPS": 0.045,
    "SALES": 0.035,
    "CS": 0.050,
    "FIN": 0.020,
    "MKT": 0.030,
    "HR": 0.020,
    "ADMIN": 0.025
}


REMOTE_RATES = {
    "IT": 0.18,
    "OPS": 0.02,
    "SALES": 0.10,
    "CS": 0.08,
    "FIN": 0.06,
    "MKT": 0.12,
    "HR": 0.06,
    "ADMIN": 0.02
}


def date_range(start, end):

    current = start

    while current <= end:

        yield current

        current += timedelta(days=1)


def is_working_day(day):

    return (
        day.weekday() < 5
        and day not in HOLIDAYS
    )


# ==========================================================
# Calculate prorated annual entitlement
# ==========================================================

def calculate_entitlement(hire_date, annual_entitlement):

    year_start = date(LEAVE_YEAR, 1, 1)
    year_end = date(LEAVE_YEAR, 12, 31)

    eligible_start = max(
        hire_date,
        year_start
    )

    eligible_days = max(
        0,
        (year_end - eligible_start).days + 1
    )

    total_year_days = (
        year_end - year_start
    ).days + 1

    allocation = (
        Decimal(annual_entitlement)
        * Decimal(eligible_days)
        / Decimal(total_year_days)
    )

    return (
        (allocation * 2).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP
        )
        / Decimal("2")
    )


# ==========================================================
# Generate one leave request
# ==========================================================

def make_leave_request(
    employee_id,
    leave_type_id,
    selected_days,
    hire_date,
    reviewer_id,
    status
):

    start_date = selected_days[0]
    end_date = selected_days[-1]

    if status == "approved":

        decision_date = max(
            hire_date,
            start_date - timedelta(days=1)
        )

        created_at = datetime.combine(
            decision_date,
            time(8, 0),
            tzinfo=IST
        )

        decided_at = datetime.combine(
            decision_date,
            time(8, 30),
            tzinfo=IST
        )

        decided_by_id = reviewer_id
        decision_note = "Synthetic historical approval"

    else:

        created_at = datetime.combine(
            SEED_REFERENCE_DATE,
            time(10, 0),
            tzinfo=IST
        )

        decided_at = None
        decided_by_id = None
        decision_note = None

    return {
        "employee_id": employee_id,
        "leave_type_id": leave_type_id,
        "leave_year": LEAVE_YEAR,
        "start_date": start_date,
        "end_date": end_date,
        "requested_days": Decimal(len(selected_days)),
        "reason": "Synthetic leave record",
        "status": status,
        "decided_by_id": decided_by_id,
        "decided_at": decided_at,
        "decision_note": decision_note,
        "created_at": created_at,
        "updated_at": decided_at or created_at
    }


# ==========================================================
# Generate attendance records
# ==========================================================

def make_attendance(employee, day, approved_days, rng):

    scheduled_minutes = (
        240 if employee["employment_type"] == "part_time"
        else 480
    )

    worked_minutes = 0
    check_in = None
    check_out = None

    if day in HOLIDAYS:

        status = "holiday"
        scheduled_minutes = 0

    elif day.weekday() >= 5:

        status = "weekly_off"
        scheduled_minutes = 0

    elif day in approved_days:

        status = "leave"

    else:

        department = employee["department_code"]

        absence_rate = ABSENCE_RATES[department]
        remote_rate = REMOTE_RATES[department]

        probability = rng.random()

        if probability < absence_rate:

            status = "absent"

        elif probability < absence_rate + remote_rate:

            status = "remote"

        elif probability < absence_rate + remote_rate + 0.025:

            status = "half_day"

        else:

            status = "present"

        if status in ("present", "remote", "half_day"):

            if status == "half_day":

                worked_minutes = scheduled_minutes // 2

            else:

                worked_minutes = (
                    scheduled_minutes
                    + rng.randint(-20, 20)
                )

            check_in = (
                datetime.combine(
                    day,
                    time(9, 0),
                    tzinfo=IST
                )
                + timedelta(
                    minutes=rng.randint(-10, 25)
                )
            )

            break_minutes = (
                60
                if scheduled_minutes == 480
                and status != "half_day"
                else 0
            )

            check_out = check_in + timedelta(
                minutes=worked_minutes + break_minutes
            )

    return {
        "employee_id": employee["employee_id"],
        "department_id": employee["department_id"],
        "work_date": day,
        "scheduled_minutes": scheduled_minutes,
        "worked_minutes": worked_minutes,
        "check_in": check_in,
        "check_out": check_out,
        "status": status
    }


# ==========================================================
# Build complete workforce history
# ==========================================================

def build_history(employees, leave_type_ids, reviewer_id):

    rng = Random(RANDOM_SEED + 1)

    attendance_records = []
    leave_balances = []
    leave_requests = []

    future_working_days = [
        day
        for day in date_range(
            SEED_REFERENCE_DATE + timedelta(days=1),
            date(LEAVE_YEAR, 12, 31)
        )
        if is_working_day(day)
    ]

    for employee in sorted(
        employees,
        key=lambda item: item["employee_code"]
    ):

        employee_id = employee["employee_id"]
        hire_date = employee["hire_date"]

        employment_days = list(
            date_range(
                max(hire_date, HISTORY_START),
                SEED_REFERENCE_DATE
            )
        )

        working_days = [
            day
            for day in employment_days
            if is_working_day(day)
        ]

        available_workdays = set(working_days)

        approved_days = set()

        pending_code = (
            rng.choice(["AL", "CL"])
            if rng.random() < 0.10
            else None
        )

        for code, policy in LEAVE_TYPES.items():

            allocation = calculate_entitlement(
                hire_date,
                policy["entitlement"]
            )

            used = Decimal("0")
            reserved = Decimal("0")

            target_days = min(
                int(allocation),
                rng.randint(
                    0,
                    policy["history_limit"]
                ),
                len(available_workdays)
            )

            remaining = target_days

            while remaining > 0 and available_workdays:

                block_size = min(
                    remaining,
                    3 if code == "AL" else 2
                )

                candidates = []

                for index in range(
                    len(working_days) - block_size + 1
                ):

                    block = working_days[
                        index:index + block_size
                    ]

                    if all(
                        day in available_workdays
                        for day in block
                    ):

                        candidates.append(block)

                if not candidates:

                    candidates = [
                        [day]
                        for day in working_days
                        if day in available_workdays
                    ]

                selected_days = rng.choice(candidates)

                leave_requests.append(
                    make_leave_request(
                        employee_id,
                        leave_type_ids[code],
                        selected_days,
                        hire_date,
                        reviewer_id,
                        "approved"
                    )
                )

                approved_days.update(selected_days)

                available_workdays.difference_update(
                    selected_days
                )

                used += Decimal(len(selected_days))

                remaining -= len(selected_days)

            # Generate occasional pending future leave
            if (
                code == pending_code
                and allocation - used >= 1
                and future_working_days
            ):

                pending_day = rng.choice(
                    future_working_days
                )

                leave_requests.append(
                    make_leave_request(
                        employee_id,
                        leave_type_ids[code],
                        [pending_day],
                        hire_date,
                        reviewer_id,
                        "pending"
                    )
                )

                reserved = Decimal("1")

            leave_balances.append({
                "employee_id": employee_id,
                "leave_type_id": leave_type_ids[code],
                "leave_year": LEAVE_YEAR,
                "allocated_days": allocation,
                "used_days": used,
                "reserved_days": reserved
            })

        for day in employment_days:

            attendance_records.append(
                make_attendance(
                    employee,
                    day,
                    approved_days,
                    rng
                )
            )

    return (
        attendance_records,
        leave_balances,
        leave_requests
    )