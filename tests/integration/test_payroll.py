from datetime import date
from decimal import Decimal

import pytest

from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select

from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.db.session import SessionLocal
from backend.app.main import app
from backend.app.models import Payroll, Role, User
from backend.app.repositories.payroll_repository import (
    PayrollRepository,
)
from backend.app.schemas.payroll import (
    PayrollHistoryQuery,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)
from backend.app.services.payroll_service import (
    PayrollService,
)


@pytest.fixture
def payroll_context():

    with SessionLocal() as db:

        principals = {}

        for role in [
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
                    Role.name == role,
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

            principals[role] = principal

        own_id = principals["employee"].employee_id

        first_month = db.scalar(
            select(
                func.min(Payroll.payroll_month)
            ).where(
                Payroll.employee_id == own_id
            )
        )

        assert first_month is not None

        month = first_month.replace(day=1)

        filters = PayrollHistoryQuery(
            start_month=month,
            end_month=month,
        )

        other_id = db.scalar(
            select(Payroll.employee_id)
            .where(
                Payroll.employee_id != own_id,
                Payroll.payroll_month >= month,
                Payroll.payroll_month
                < filters.end_exclusive,
            )
            .limit(1)
        )

        assert other_id is not None

        yield {
            "db": db,
            "principals": principals,
            "own_id": own_id,
            "other_id": other_id,
            "month": month,
            "history": filters,
        }


def summary_filters(context, **kwargs):

    return PayrollSummaryQuery(
        start_month=context["month"],
        end_month=context["month"],
        **kwargs,
    )


def test_employee_own_payroll(payroll_context):

    c = payroll_context

    result = PayrollService.get_my_payroll(
        c["db"],
        c["principals"]["employee"],
        c["history"],
    )

    assert result.employee_id == c["own_id"]
    assert result.total > 0

    for item in result.items:

        assert isinstance(
            item.gross_pay,
            Decimal,
        )

        assert item.net_pay == (
            item.gross_pay - item.deductions
        )


def test_hr_can_read_other_payroll(payroll_context):

    c = payroll_context

    result = PayrollService.get_employee_payroll(
        c["db"],
        c["principals"]["hr_manager"],
        c["other_id"],
        c["history"],
    )

    assert result.employee_id == c["other_id"]
    assert result.total > 0


def test_employee_other_payroll_denied(
    payroll_context,
    monkeypatch,
):

    c = payroll_context

    def unexpected_query(*args, **kwargs):

        pytest.fail("Unauthorized payroll query.")

    monkeypatch.setattr(
        PayrollRepository,
        "employee_exists",
        staticmethod(unexpected_query),
    )

    with pytest.raises(AuthorizationDenied):

        PayrollService.get_employee_payroll(
            c["db"],
            c["principals"]["employee"],
            c["other_id"],
            c["history"],
        )


def test_admin_other_payroll_denied(payroll_context):

    c = payroll_context

    with pytest.raises(AuthorizationDenied):

        PayrollService.get_employee_payroll(
            c["db"],
            c["principals"]["admin"],
            c["other_id"],
            c["history"],
        )


def test_employee_own_salary(payroll_context):

    c = payroll_context

    result = PayrollService.get_my_salary(
        c["db"],
        c["principals"]["employee"],
        SalaryHistoryQuery(),
    )

    assert result.employee_id == c["own_id"]
    assert result.total > 0

    for item in result.items:

        assert item.monthly_gross == (
            item.basic_salary
            + item.hra
            + item.other_allowances
        )


def test_employee_other_salary_denied(payroll_context):

    c = payroll_context

    with pytest.raises(AuthorizationDenied):

        PayrollService.get_employee_salary(
            c["db"],
            c["principals"]["employee"],
            c["other_id"],
            SalaryHistoryQuery(),
        )


def test_organization_payroll_totals(payroll_context):

    c = payroll_context
    filters = summary_filters(c)

    result = PayrollService.get_organization_summary(
        c["db"],
        c["principals"]["hr_manager"],
        filters,
    )

    currency = func.upper(
        func.trim(Payroll.currency)
    )

    expected = c["db"].execute(
        select(
            currency,
            func.count(Payroll.id),
            func.sum(Payroll.gross_pay),
            func.sum(Payroll.deductions),
            func.sum(Payroll.net_pay),
        )
        .where(
            Payroll.payroll_month
            >= filters.start_month,

            Payroll.payroll_month
            < filters.end_exclusive,
        )
        .group_by(currency)
    ).all()

    expected_totals = {
        row[0]: tuple(row[1:])
        for row in expected
    }

    actual_totals = {
        item.currency: (
            item.record_count,
            item.total_gross,
            item.total_deductions,
            item.total_net,
        )
        for item in result.currency_totals
    }

    assert actual_totals == expected_totals

    assert result.record_count == sum(
        item.record_count
        for item in result.currency_totals
    )


def test_organization_payroll_access_denied(
    payroll_context,
):

    c = payroll_context

    for role in ["employee", "admin"]:

        with pytest.raises(AuthorizationDenied):

            PayrollService.get_organization_summary(
                c["db"],
                c["principals"][role],
                summary_filters(c),
            )


def test_department_payroll_totals(payroll_context):

    c = payroll_context

    filters = summary_filters(c)
    principal = c["principals"]["hr_manager"]

    departments = (
        PayrollService.get_department_summaries(
            c["db"],
            principal,
            filters,
        )
    )

    organization = (
        PayrollService.get_organization_summary(
            c["db"],
            principal,
            filters,
        )
    )

    assert sum(
        item.summary.record_count
        for item in departments
    ) == organization.record_count

    for total in organization.currency_totals:

        department_gross = sum(
            (
                item.total_gross

                for department in departments

                for item in (
                    department.summary.currency_totals
                )

                if item.currency == total.currency
            ),
            Decimal("0.00"),
        )

        assert department_gross == total.total_gross


def test_payroll_status_and_department_filter(
    payroll_context,
):

    c = payroll_context
    filters = summary_filters(c)

    record = c["db"].execute(
        select(
            Payroll.status,
            Payroll.department_id,
        )
        .where(
            Payroll.payroll_month
            >= filters.start_month,

            Payroll.payroll_month
            < filters.end_exclusive,
        )
        .limit(1)
    ).one()

    result = PayrollService.get_organization_summary(
        c["db"],
        c["principals"]["hr_manager"],
        summary_filters(
            c,
            status=record.status.upper(),
            department_id=record.department_id,
        ),
    )

    assert result.record_count > 0

    assert all(
        item.status == record.status.lower()
        for item in result.status_breakdown
    )

    expected = c["db"].scalar(
        select(func.count(Payroll.id))
        .where(
            Payroll.payroll_month
            >= filters.start_month,

            Payroll.payroll_month
            < filters.end_exclusive,

            Payroll.department_id
            == record.department_id,

            func.lower(
                func.trim(Payroll.status)
            ) == record.status.strip().lower(),
        )
    )

    assert result.record_count == expected


def test_payroll_without_records(payroll_context):

    c = payroll_context

    latest = c["db"].scalar(
        select(func.max(Payroll.payroll_month))
    )

    month = date(
        latest.year + int(latest.month == 12),
        latest.month % 12 + 1,
        1,
    )

    result = PayrollService.get_organization_summary(
        c["db"],
        c["principals"]["hr_manager"],
        PayrollSummaryQuery(
            start_month=month,
            end_month=month,
        ),
    )

    assert not result.data_available
    assert result.record_count == 0
    assert result.currency_totals == []


def test_invalid_payroll_period():

    invalid_periods = [
        {
            "start_month": date(2026, 1, 2),
            "end_month": date(2026, 2, 1),
        },
        {
            "start_month": date(2026, 3, 1),
            "end_month": date(2026, 1, 1),
        },
        {
            "start_month": date(2026, 1, 1),
            "end_month": date(2028, 1, 1),
        },
    ]

    for period in invalid_periods:

        with pytest.raises(ValidationError):

            PayrollSummaryQuery(**period)


def test_payroll_api_authorization(
    payroll_context,
    committed_session_factory,
    monkeypatch,
):

    c = payroll_context

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr(
            "payroll-test-secret-" + "x" * 48
        ),
    )

    tokens = {}

    for role in [
        "employee",
        "hr_manager",
        "admin",
    ]:

        principal = c["principals"][role]

        credentials = committed_session_factory(
            principal
        )

        tokens[role] = create_access_token(
            principal.user_id,
            credentials.session_id,
        )

    params = {
        "start_month": str(c["month"]),
        "end_month": str(c["month"]),
    }

    with TestClient(app) as client:

        for role, expected_status in [
            ("employee", 403),
            ("hr_manager", 200),
            ("admin", 403),
        ]:

            response = client.get(
                "/api/v1/payroll/summary",
                params=params,
                headers={
                    "Authorization": (
                        f"Bearer {tokens[role]}"
                    )
                },
            )

            assert (
                response.status_code
                == expected_status
            )

        own_payroll = client.get(
            "/api/v1/payroll/me/history",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['employee']}"
                )
            },
        )

        assert own_payroll.status_code == 200