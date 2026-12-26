
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.agents.tools.leave_tools import (
    build_leave_tools,
)
from backend.app.core.authorization import AuthorizationDenied
from backend.app.schemas.leave import (
    LeaveBalanceItem,
    LeaveBalanceResponse,
    LeaveRequestItem,
    LeaveRequestResponse,
    LeaveSummaryItem,
    LeaveOrganizationSummary,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.leave_service import LeaveService


YEAR = {"leave_year": 2026}


@pytest.fixture
def context():

    principal = AuthenticatedPrincipal(
        user_id=1,
        email="employee@workforceiq.com",
        role="employee",
        employee_id=101,
        permissions=frozenset({
            "leave:read:self",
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
        for item in build_leave_tools(context)
    }


@pytest.fixture
def balances():

    return LeaveBalanceResponse(
        employee_id=101,
        leave_year=2026,
        data_available=True,
        balances=[
            LeaveBalanceItem(
                leave_type_id=1,
                leave_type_code="AL",
                leave_type_name="Annual Leave",
                is_paid=True,
                allocated_days=Decimal("24.00"),
                used_days=Decimal("8.50"),
                reserved_days=Decimal("3.00"),
                available_days=Decimal("12.50"),
            ),
            LeaveBalanceItem(
                leave_type_id=2,
                leave_type_code="UL",
                leave_type_name="Unpaid Leave",
                is_paid=False,
                allocated_days=Decimal("10.00"),
                used_days=Decimal("2.00"),
                reserved_days=Decimal("0.00"),
                available_days=Decimal("8.00"),
            ),
        ],
    )


@pytest.fixture
def requests():

    return LeaveRequestResponse(
        employee_id=101,
        leave_year=2026,
        items=[
            LeaveRequestItem(
                request_id=1,
                employee_id=101,
                leave_type_id=1,
                leave_type_code="AL",
                leave_type_name="Annual Leave",
                leave_year=2026,
                start_date=date(2026, 12, 28),
                end_date=date(2026, 12, 30),
                requested_days=Decimal("3.00"),
                status="pending",
                decided_at=None,
            )
        ],
        total=1,
        limit=20,
        offset=0,
    )


@pytest.fixture
def summary():

    return LeaveOrganizationSummary(
        leave_year=2026,
        total_requests=15,
        total_requested_days=Decimal("32.50"),
        breakdown=[
            LeaveSummaryItem(
                leave_type_id=1,
                leave_type_code="AL",
                leave_type_name="Annual Leave",
                status="approved",
                request_count=10,
                requested_days=Decimal("25.00"),
            ),
            LeaveSummaryItem(
                leave_type_id=1,
                leave_type_code="AL",
                leave_type_name="Annual Leave",
                status="pending",
                request_count=5,
                requested_days=Decimal("7.50"),
            ),
        ],
    )


@pytest.fixture
def responses(balances, requests, summary):

    return {
        "balances": balances,
        "requests": requests,
        "summary": summary,
    }


def test_leave_tool_registry(tools):

    assert set(tools) == {
        "get_my_leave_balances",
        "get_employee_leave_balances",
        "get_my_leave_requests",
        "get_employee_leave_requests",
        "get_organization_leave_summary",
    }

    forbidden = {
        "db",
        "principal",
        "context",
        "role",
        "user_id",
        "permissions",
    }

    for leave_tool in tools.values():

        assert forbidden.isdisjoint(
            leave_tool.args
        )


@pytest.mark.parametrize(
    "tool_name,service_name,arguments,response_key",
    [
        (
            "get_my_leave_balances",
            "get_my_balances",
            YEAR,
            "balances",
        ),
        (
            "get_employee_leave_balances",
            "get_employee_balances",
            {**YEAR, "employee_id": 101},
            "balances",
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "status": "pending"},
            "requests",
        ),
        (
            "get_employee_leave_requests",
            "get_employee_requests",
            {**YEAR, "employee_id": 101},
            "requests",
        ),
        (
            "get_organization_leave_summary",
            "get_organization_summary",
            YEAR,
            "summary",
        ),
    ],
)
def test_successful_leave_tools(
    tools,
    context,
    responses,
    tool_name,
    service_name,
    arguments,
    response_key,
):

    response = responses[response_key]

    with patch.object(
        LeaveService,
        service_name,
        return_value=response,
    ) as mock_service:

        result = tools[tool_name].invoke(arguments)

        mock_service.assert_called_once()

        received = mock_service.call_args.kwargs

        assert received["db"] is context.db

        assert (
            received["principal"]
            is context.principal
        )

        assert received["filters"].leave_year == 2026

        if "employee_id" in arguments:

            assert (
                received["employee_id"]
                == arguments["employee_id"]
            )

        if "status" in arguments:

            assert received["filters"].status == (
                arguments["status"]
            )

        assert result == response.model_dump(
            mode="json"
        )

        if response_key == "balances":

            assert result["balances"][0][
                "available_days"
            ] == "12.50"

            assert result["balances"][0][
                "is_paid"
            ] is True

            assert result["balances"][1][
                "is_paid"
            ] is False

        if response_key == "requests":

            assert result["items"][0][
                "status"
            ] == "pending"

        if response_key == "summary":

            assert result["total_requested_days"] == (
                "32.50"
            )


@pytest.mark.parametrize(
    "tool_name,service_name,arguments",
    [
        (
            "get_my_leave_balances",
            "get_my_balances",
            {"leave_year": 1999},
        ),
        (
            "get_my_leave_balances",
            "get_my_balances",
            {"leave_year": 2101},
        ),
        (
            "get_employee_leave_balances",
            "get_employee_balances",
            {**YEAR, "employee_id": 0},
        ),
        (
            "get_employee_leave_requests",
            "get_employee_requests",
            {**YEAR, "employee_id": -1},
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "limit": 0},
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "limit": 101},
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "offset": -1},
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "offset": 10001},
        ),
        (
            "get_my_leave_requests",
            "get_my_requests",
            {**YEAR, "status": "a" * 21},
        ),
    ],
)
def test_invalid_leave_arguments(
    tools,
    tool_name,
    service_name,
    arguments,
):

    with patch.object(
        LeaveService,
        service_name,
    ) as mock_service:

        with pytest.raises(
            (ValidationError, ValueError)
        ):

            tools[tool_name].invoke(arguments)

        mock_service.assert_not_called()


@pytest.mark.parametrize(
    "tool_name,arguments",
    [
        (
            "get_employee_leave_balances",
            {**YEAR, "employee_id": 999},
        ),
        (
            "get_employee_leave_requests",
            {**YEAR, "employee_id": 999},
        ),
        (
            "get_organization_leave_summary",
            YEAR,
        ),
    ],
)
def test_real_service_authorization(
    tools,
    tool_name,
    arguments,
):

    repository_path = (
        "backend.app.services.leave_service"
        ".LeaveRepository"
    )

    with patch(repository_path) as mock_repository:

        with pytest.raises(AuthorizationDenied):

            tools[tool_name].invoke(arguments)

        assert mock_repository.mock_calls == []


def test_missing_leave_balances(
    tools,
    balances,
):

    empty = balances.model_copy(
        update={
            "data_available": False,
            "balances": [],
        }
    )

    with patch.object(
        LeaveService,
        "get_my_balances",
        return_value=empty,
    ):

        result = tools[
            "get_my_leave_balances"
        ].invoke(YEAR)

        assert result["data_available"] is False

        assert result["balances"] == []


def test_leave_request_pagination(
    tools,
    requests,
):

    paginated = requests.model_copy(
        update={
            "total": 12,
            "limit": 1,
            "offset": 2,
        }
    )

    with patch.object(
        LeaveService,
        "get_my_requests",
        return_value=paginated,
    ) as mock_service:

        result = tools[
            "get_my_leave_requests"
        ].invoke({
            **YEAR,
            "limit": 1,
            "offset": 2,
            "status": "pending",
        })

        filters = mock_service.call_args.kwargs[
            "filters"
        ]

        assert filters.limit == 1
        assert filters.offset == 2
        assert filters.status == "pending"

        assert result["total"] == 12

        assert len(result["items"]) == 1
