from decimal import Decimal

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
from backend.app.models import (
    LeaveBalance,
    LeaveRequest,
    Role,
    User,
)
from backend.app.repositories.leave_repository import (
    LeaveRepository,
)
from backend.app.schemas.leave import (
    LeaveRequestQuery,
    LeaveYearQuery,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)
from backend.app.services.leave_service import (
    LeaveService,
)


@pytest.fixture
def leave_context():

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

        leave_year = db.scalar(
            select(
                func.max(LeaveBalance.leave_year)
            ).where(
                LeaveBalance.employee_id == own_id
            )
        )

        assert leave_year is not None

        other_id = db.scalar(
            select(LeaveBalance.employee_id)
            .where(
                LeaveBalance.employee_id != own_id,
                LeaveBalance.leave_year == leave_year,
            )
            .limit(1)
        )

        assert other_id is not None

        yield {
            "db": db,
            "principals": principals,
            "own_id": own_id,
            "other_id": other_id,
            "year": leave_year,
        }


def year_filter(context):

    return LeaveYearQuery(
        leave_year=context["year"]
    )


def test_employee_own_leave_balance(
    leave_context,
):

    c = leave_context

    result = LeaveService.get_my_balances(
        c["db"],
        c["principals"]["employee"],
        year_filter(c),
    )

    assert result.employee_id == c["own_id"]
    assert result.data_available

    for balance in result.balances:

        assert balance.available_days == (
            balance.allocated_days
            - balance.used_days
            - balance.reserved_days
        )

        assert isinstance(
            balance.available_days,
            Decimal,
        )


def test_hr_manager_other_employee_balance(
    leave_context,
):

    c = leave_context

    result = LeaveService.get_employee_balances(
        c["db"],
        c["principals"]["hr_manager"],
        c["other_id"],
        year_filter(c),
    )

    assert result.employee_id == c["other_id"]
    assert result.data_available


def test_employee_other_balance_denied(
    leave_context,
    monkeypatch,
):

    c = leave_context

    def unexpected_query(*args, **kwargs):

        pytest.fail(
            "Unauthorized leave query."
        )

    monkeypatch.setattr(
        LeaveRepository,
        "employee_exists",
        staticmethod(unexpected_query),
    )

    with pytest.raises(AuthorizationDenied):

        LeaveService.get_employee_balances(
            c["db"],
            c["principals"]["employee"],
            c["other_id"],
            year_filter(c),
        )


def test_admin_other_balance_denied(
    leave_context,
):

    c = leave_context

    with pytest.raises(AuthorizationDenied):

        LeaveService.get_employee_balances(
            c["db"],
            c["principals"]["admin"],
            c["other_id"],
            year_filter(c),
        )


def test_employee_own_leave_requests(
    leave_context,
):

    c = leave_context

    result = LeaveService.get_my_requests(
        c["db"],
        c["principals"]["employee"],
        LeaveRequestQuery(
            leave_year=c["year"]
        ),
    )

    expected_count = c["db"].scalar(
        select(
            func.count(LeaveRequest.id)
        ).where(
            LeaveRequest.employee_id == c["own_id"],
            LeaveRequest.leave_year == c["year"],
        )
    )

    assert result.total == expected_count

    assert all(
        item.employee_id == c["own_id"]
        for item in result.items
    )

    for item in result.items:

        assert "reason" not in item.model_dump()


def test_leave_request_filter_and_pagination(
    leave_context,
):

    c = leave_context

    db = c["db"]

    record = db.execute(
        select(
            LeaveRequest.employee_id,
            LeaveRequest.status,
        )
        .where(
            LeaveRequest.leave_year == c["year"]
        )
        .limit(1)
    ).one()

    result = LeaveService.get_employee_requests(
        db,
        c["principals"]["hr_manager"],
        record.employee_id,
        LeaveRequestQuery(
            leave_year=c["year"],
            status=record.status.upper(),
            limit=1,
        ),
    )

    assert len(result.items) == 1

    assert result.items[0].status.lower() == (
        record.status.lower()
    )


def test_organization_leave_totals(
    leave_context,
):

    c = leave_context

    result = LeaveService.get_organization_summary(
        c["db"],
        c["principals"]["hr_manager"],
        year_filter(c),
    )

    expected_count, expected_days = (
        c["db"].execute(
            select(
                func.count(LeaveRequest.id),
                func.coalesce(
                    func.sum(
                        LeaveRequest.requested_days
                    ),
                    0,
                ),
            ).where(
                LeaveRequest.leave_year == c["year"]
            )
        ).one()
    )

    assert result.total_requests == expected_count

    assert result.total_requested_days == (
        expected_days
    )


def test_employee_organization_leave_denied(
    leave_context,
):

    c = leave_context

    with pytest.raises(AuthorizationDenied):

        LeaveService.get_organization_summary(
            c["db"],
            c["principals"]["employee"],
            year_filter(c),
        )


def test_admin_organization_leave_denied(
    leave_context,
):

    c = leave_context

    with pytest.raises(AuthorizationDenied):

        LeaveService.get_organization_summary(
            c["db"],
            c["principals"]["admin"],
            year_filter(c),
        )


def test_leave_balance_missing_year(
    leave_context,
):

    c = leave_context

    existing_years = set(
        c["db"].scalars(
            select(
                LeaveBalance.leave_year
            ).distinct()
        ).all()
    )

    unused_year = next(
        year
        for year in range(2000, 2101)
        if year not in existing_years
    )

    result = LeaveService.get_my_balances(
        c["db"],
        c["principals"]["employee"],
        LeaveYearQuery(
            leave_year=unused_year,
        ),
    )

    assert not result.data_available

    assert result.balances == []


def test_invalid_leave_filters():

    for filters in [
        {"leave_year": 1999},
        {"leave_year": 2101},
        {"leave_year": 2026, "limit": 101},
        {"leave_year": 2026, "offset": -1},
    ]:

        with pytest.raises(ValidationError):

            LeaveRequestQuery(**filters)


def test_leave_api_authorization(
    leave_context,
    committed_session_factory,
    monkeypatch,
):

    c = leave_context

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr(
            "leave-test-secret-" + "x" * 48
        ),
    )

    tokens = {}

    for role in ["employee", "hr_manager"]:

        principal = c["principals"][role]

        credentials = committed_session_factory(
            principal
        )

        tokens[role] = create_access_token(
            principal.user_id,
            credentials.session_id,
        )

    params = {
        "leave_year": c["year"]
    }

    with TestClient(app) as client:

        own_balance = client.get(
            "/api/v1/leave/me/balances",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['employee']}"
                )
            },
        )

        denied = client.get(
            "/api/v1/leave/summary",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['employee']}"
                )
            },
        )

        allowed = client.get(
            "/api/v1/leave/summary",
            params=params,
            headers={
                "Authorization": (
                    f"Bearer {tokens['hr_manager']}"
                )
            },
        )

    assert own_balance.status_code == 200
    assert denied.status_code == 403
    assert allowed.status_code == 200