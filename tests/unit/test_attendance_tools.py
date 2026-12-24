
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.agents.tools.attendance_tools import (
    build_attendance_tools,
)
from backend.app.core.authorization import AuthorizationDenied
from backend.app.schemas.attendance import (
    AttendanceSummary,
    DepartmentAttendanceSummary,
    EmployeeAttendanceReport,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


SERVICE_PATH = (
    "backend.app.agents.tools.attendance_tools"
    ".AttendanceService"
)

VALID_PERIOD = {
    "start_date": "2026-12-01",
    "end_date": "2026-12-15",
}


@pytest.fixture
def context():

    principal = AuthenticatedPrincipal(
        user_id=1,
        email="employee@workforceiq.com",
        role="employee",
        employee_id=101,
        permissions=frozenset({
            "attendance:read:self"
        }),
    )

    return AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )


@pytest.fixture
def tools(context):

    return {
        item.name: item
        for item in build_attendance_tools(context)
    }


@pytest.fixture
def summary():

    return AttendanceSummary(
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 15),
        data_available=True,
        recorded_employee_days=15,
        scheduled_employee_days=12,
        worked_employee_days=10,
        absent_employee_days=2,
        total_scheduled_minutes=5760,
        total_worked_minutes=4800,
        worked_day_rate_percent=83.33,
        absenteeism_rate_percent=16.67,
        status_counts={
            "present": 10,
            "absent": 2,
            "weekend": 3,
        },
    )


@pytest.fixture
def report(summary):

    return EmployeeAttendanceReport(
        employee_id=101,
        summary=summary,
        records=[],
    )


def test_attendance_tools_registered(tools):

    assert set(tools) == {
        "get_my_attendance",
        "get_employee_attendance",
        "get_organization_attendance",
        "get_department_attendance",
    }


def test_security_context_not_exposed(tools):

    forbidden = {
        "db",
        "principal",
        "context",
        "role",
        "user_id",
        "permissions",
    }

    for attendance_tool in tools.values():

        assert forbidden.isdisjoint(
            attendance_tool.args
        )


def test_get_my_attendance(
    tools,
    context,
    report,
):

    with patch(
        f"{SERVICE_PATH}.get_my_report",
        return_value=report,
    ) as mock_service:

        result = tools[
            "get_my_attendance"
        ].invoke(VALID_PERIOD)

        assert result["employee_id"] == 101

        assert (
            result["summary"]["absent_employee_days"]
            == 2
        )

        arguments = mock_service.call_args.kwargs

        assert arguments["db"] is context.db

        assert (
            arguments["principal"]
            is context.principal
        )

        assert arguments["period"].start_date == date(
            2026, 12, 1
        )

        assert arguments["period"].end_date == date(
            2026, 12, 15
        )


def test_get_employee_attendance(
    tools,
    context,
    report,
):

    with patch(
        f"{SERVICE_PATH}.get_employee_report",
        return_value=report,
    ) as mock_service:

        result = tools[
            "get_employee_attendance"
        ].invoke({
            **VALID_PERIOD,
            "employee_id": 101,
        })

        assert result["employee_id"] == 101

        arguments = mock_service.call_args.kwargs

        assert arguments["employee_id"] == 101

        assert (
            arguments["principal"]
            is context.principal
        )


def test_organization_attendance(
    tools,
    context,
    summary,
):

    with patch(
        f"{SERVICE_PATH}.get_organization_summary",
        return_value=summary,
    ) as mock_service:

        result = tools[
            "get_organization_attendance"
        ].invoke(VALID_PERIOD)

        assert result["worked_day_rate_percent"] == 83.33

        assert (
            mock_service.call_args.kwargs["principal"]
            is context.principal
        )


def test_department_attendance(
    tools,
    context,
    summary,
):

    department = DepartmentAttendanceSummary(
        department_id=1,
        department_code="IT",
        department_name="IT & Engineering",
        summary=summary,
    )

    with patch(
        f"{SERVICE_PATH}.get_department_summaries",
        return_value=[department],
    ) as mock_service:

        result = tools[
            "get_department_attendance"
        ].invoke(VALID_PERIOD)

        assert len(result) == 1

        assert result[0]["department_code"] == "IT"

        assert (
            mock_service.call_args.kwargs["principal"]
            is context.principal
        )


@pytest.mark.parametrize(
    "employee_id",
    [0, -1, -100],
)
def test_invalid_employee_id(tools, employee_id):

    with patch(
        f"{SERVICE_PATH}.get_employee_report"
    ) as mock_service:

        with pytest.raises(ValueError):

            tools[
                "get_employee_attendance"
            ].invoke({
                **VALID_PERIOD,
                "employee_id": employee_id,
            })

        mock_service.assert_not_called()


@pytest.mark.parametrize(
    "period",
    [
        {
            "start_date": "2026-12-15",
            "end_date": "2026-12-01",
        },
        {
            "start_date": "2025-01-01",
            "end_date": "2026-01-02",
        },
        {
            "start_date": "invalid-date",
            "end_date": "2026-12-15",
        },
        {
            "start_date": "2026-02-30",
            "end_date": "2026-12-15",
        },
    ],
)
def test_invalid_attendance_period(tools, period):

    with patch(
        f"{SERVICE_PATH}.get_my_report"
    ) as mock_service:

        with pytest.raises(ValidationError):

            tools[
                "get_my_attendance"
            ].invoke(period)

        mock_service.assert_not_called()


def test_single_day_period(tools, report):

    with patch(
        f"{SERVICE_PATH}.get_my_report",
        return_value=report,
    ) as mock_service:

        tools["get_my_attendance"].invoke({
            "start_date": "2026-12-01",
            "end_date": "2026-12-01",
        })

        period = mock_service.call_args.kwargs["period"]

        assert period.start_date == period.end_date


def test_maximum_allowed_period(tools, report):

    with patch(
        f"{SERVICE_PATH}.get_my_report",
        return_value=report,
    ) as mock_service:

        tools["get_my_attendance"].invoke({
            "start_date": "2025-01-01",
            "end_date": "2026-01-01",
        })

        period = mock_service.call_args.kwargs["period"]

        assert (
            period.end_date - period.start_date
        ).days == 365


@pytest.mark.parametrize(
    "tool_name,service_name,arguments",
    [
        (
            "get_my_attendance",
            "get_my_report",
            VALID_PERIOD,
        ),
        (
            "get_employee_attendance",
            "get_employee_report",
            {
                **VALID_PERIOD,
                "employee_id": 999,
            },
        ),
        (
            "get_organization_attendance",
            "get_organization_summary",
            VALID_PERIOD,
        ),
        (
            "get_department_attendance",
            "get_department_summaries",
            VALID_PERIOD,
        ),
    ],
)
def test_unauthorized_attendance_access(
    tools,
    context,
    tool_name,
    service_name,
    arguments,
):

    with patch(
        f"{SERVICE_PATH}.{service_name}",
        side_effect=AuthorizationDenied(
            "Access denied."
        ),
    ) as mock_service:

        with pytest.raises(AuthorizationDenied):

            tools[tool_name].invoke(arguments)

        assert (
            mock_service.call_args.kwargs["principal"]
            is context.principal
        )


def test_missing_attendance_data(tools, summary):

    empty_summary = summary.model_copy(
        update={
            "data_available": False,
            "recorded_employee_days": 0,
            "scheduled_employee_days": 0,
            "worked_employee_days": 0,
            "absent_employee_days": 0,
            "total_scheduled_minutes": 0,
            "total_worked_minutes": 0,
            "worked_day_rate_percent": None,
            "absenteeism_rate_percent": None,
            "status_counts": {},
        }
    )

    with patch(
        f"{SERVICE_PATH}.get_organization_summary",
        return_value=empty_summary,
    ):

        result = tools[
            "get_organization_attendance"
        ].invoke(VALID_PERIOD)

        assert result["data_available"] is False

        assert result["worked_day_rate_percent"] is None

        assert result["absenteeism_rate_percent"] is None
