from datetime import timedelta

import pytest

from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select

from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.core.config import settings
from backend.app.core.security import (
    create_access_token,
)
from backend.app.db.session import SessionLocal
from backend.app.main import app
from backend.app.models import Attendance, Role, User
from backend.app.repositories.attendance_repository import (
    AttendanceRepository,
)
from backend.app.schemas.attendance import (
    AttendancePeriod,
)
from backend.app.services.attendance_service import (
    AttendanceService,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)


@pytest.fixture
def attendance_context():

    with SessionLocal() as db:

        principals = {}

        for role_name in [
            "employee",
            "hr_manager",
            "admin",
        ]:

            user_id = db.scalar(
                select(User.id)
                .join(
                    Role,
                    User.role_id == Role.id,
                )
                .where(
                    Role.name == role_name,
                    User.is_active.is_(True),
                )
                .limit(1)
            )

            assert user_id is not None

            principal = load_authenticated_user(
                db,
                user_id,
            )

            assert principal is not None

            principals[role_name] = principal

        own_id = principals["employee"].employee_id

        first_date = db.scalar(
            select(
                func.min(Attendance.work_date)
            ).where(
                Attendance.employee_id == own_id
            )
        )

        assert first_date is not None

        period = AttendancePeriod(
            start_date=first_date,
            end_date=first_date + timedelta(days=30),
        )

        other_id = db.scalar(
            select(Attendance.employee_id)
            .where(
                Attendance.employee_id != own_id,
                Attendance.work_date
                >= period.start_date,
                Attendance.work_date
                <= period.end_date,
            )
            .limit(1)
        )

        assert other_id is not None

        yield {
            "db": db,
            "principals": principals,
            "own_id": own_id,
            "other_id": other_id,
            "period": period,
        }


def test_employee_own_attendance(
    attendance_context,
):

    context = attendance_context

    result = AttendanceService.get_my_report(
        context["db"],
        context["principals"]["employee"],
        context["period"],
    )

    assert result.employee_id == context["own_id"]

    assert result.summary.data_available

    assert len(result.records) == (
        result.summary.recorded_employee_days
    )


def test_hr_can_read_other_attendance(
    attendance_context,
):

    context = attendance_context

    result = AttendanceService.get_employee_report(
        context["db"],
        context["principals"]["hr_manager"],
        context["other_id"],
        context["period"],
    )

    assert result.employee_id == context["other_id"]

    assert result.summary.data_available


def test_employee_cannot_read_other_attendance(
    attendance_context,
    monkeypatch,
):

    context = attendance_context

    def unexpected_query(*args, **kwargs):

        pytest.fail(
            "Unauthorized attendance query."
        )

    monkeypatch.setattr(
        AttendanceRepository,
        "employee_exists",
        staticmethod(unexpected_query),
    )

    with pytest.raises(AuthorizationDenied):

        AttendanceService.get_employee_report(
            context["db"],
            context["principals"]["employee"],
            context["other_id"],
            context["period"],
        )


def test_admin_cannot_read_other_attendance(
    attendance_context,
):

    context = attendance_context

    with pytest.raises(AuthorizationDenied):

        AttendanceService.get_employee_report(
            context["db"],
            context["principals"]["admin"],
            context["other_id"],
            context["period"],
        )


def test_organization_attendance_calculation(
    attendance_context,
):

    context = attendance_context

    db = context["db"]
    period = context["period"]

    result = AttendanceService.get_organization_summary(
        db,
        context["principals"]["hr_manager"],
        period,
    )

    date_conditions = (
        Attendance.work_date >= period.start_date,
        Attendance.work_date <= period.end_date,
    )

    expected_absent = db.scalar(
        select(func.count(Attendance.id))
        .where(
            *date_conditions,
            Attendance.scheduled_minutes > 0,
            func.lower(
                func.trim(Attendance.status)
            ) == "absent",
        )
    )

    expected_scheduled = db.scalar(
        select(func.count(Attendance.id))
        .where(
            *date_conditions,
            Attendance.scheduled_minutes > 0,
        )
    )

    assert result.absent_employee_days == (
        expected_absent
    )

    assert result.scheduled_employee_days == (
        expected_scheduled
    )

    assert sum(
        result.status_counts.values()
    ) == result.recorded_employee_days

    if expected_scheduled:

        assert result.absenteeism_rate_percent == (
            round(
                expected_absent
                / expected_scheduled
                * 100,
                2,
            )
        )

    else:
        assert result.absenteeism_rate_percent is None


def test_employee_organization_summary_denied(
    attendance_context,
):

    context = attendance_context

    with pytest.raises(AuthorizationDenied):

        AttendanceService.get_organization_summary(
            context["db"],
            context["principals"]["employee"],
            context["period"],
        )


def test_admin_organization_summary_denied(
    attendance_context,
):

    context = attendance_context

    with pytest.raises(AuthorizationDenied):

        AttendanceService.get_organization_summary(
            context["db"],
            context["principals"]["admin"],
            context["period"],
        )


def test_department_attendance_totals(
    attendance_context,
):

    context = attendance_context

    principal = context["principals"]["hr_manager"]

    departments = (
        AttendanceService.get_department_summaries(
            context["db"],
            principal,
            context["period"],
        )
    )

    organization = (
        AttendanceService.get_organization_summary(
            context["db"],
            principal,
            context["period"],
        )
    )

    assert sum(
        item.summary.recorded_employee_days
        for item in departments
    ) == organization.recorded_employee_days

    rates = [
        item.summary.absenteeism_rate_percent
        for item in departments
        if (
            item.summary.absenteeism_rate_percent
            is not None
        )
    ]

    assert rates == sorted(rates, reverse=True)


def test_employee_department_summary_denied(
    attendance_context,
):

    context = attendance_context

    with pytest.raises(AuthorizationDenied):

        AttendanceService.get_department_summaries(
            context["db"],
            context["principals"]["employee"],
            context["period"],
        )


def test_attendance_without_records(
    attendance_context,
):

    context = attendance_context

    max_date = context["db"].scalar(
        select(
            func.max(Attendance.work_date)
        )
    )

    future_date = max_date + timedelta(days=1)

    period = AttendancePeriod(
        start_date=future_date,
        end_date=future_date,
    )

    result = AttendanceService.get_organization_summary(
        context["db"],
        context["principals"]["hr_manager"],
        period,
    )

    assert not result.data_available

    assert result.recorded_employee_days == 0

    assert result.absenteeism_rate_percent is None


def test_invalid_attendance_period(
    attendance_context,
):

    date_value = (
        attendance_context["period"].start_date
    )

    with pytest.raises(ValidationError):

        AttendancePeriod(
            start_date=date_value,
            end_date=date_value - timedelta(days=1),
        )

    with pytest.raises(ValidationError):

        AttendancePeriod(
            start_date=date_value,
            end_date=date_value + timedelta(days=366),
        )


def test_attendance_api_authorization(
    attendance_context,
    committed_session_factory,
    monkeypatch,
):

    context = attendance_context

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr(
            "attendance-test-secret-" + "x" * 48
        ),
    )

    tokens = {}

    for role in ["hr_manager", "employee"]:

        principal = context["principals"][role]

        credentials = committed_session_factory(
            principal
        )

        tokens[role] = create_access_token(
            principal.user_id,
            credentials.session_id,
        )

    params = {
        "start_date": str(
            context["period"].start_date
        ),
        "end_date": str(
            context["period"].end_date
        ),
    }

    with TestClient(app) as client:

        allowed = client.get(
            "/api/v1/attendance/summary",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['hr_manager']}"
                )
            },
        )

        denied = client.get(
            "/api/v1/attendance/summary",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['employee']}"
                )
            },
        )

    assert allowed.status_code == 200

    assert denied.status_code == 403