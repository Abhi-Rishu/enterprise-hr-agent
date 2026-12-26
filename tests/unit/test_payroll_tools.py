
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.agents.tools.payroll_tools import (
    build_payroll_tools,
)
from backend.app.core.authorization import AuthorizationDenied
from backend.app.schemas.payroll import (
    PayrollRecord,
    PayrollHistoryResponse,
    SalaryStructureRecord,
    SalaryHistoryResponse,
    PayrollCurrencyTotal,
    PayrollSummary,
    DepartmentPayrollSummary,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.payroll_service import PayrollService


PERIOD = {
    "start_month": "2026-11-01",
    "end_month": "2026-11-01",
}


@pytest.fixture
def context():

    principal = AuthenticatedPrincipal(
        user_id=1,
        email="employee@workforceiq.com",
        role="employee",
        employee_id=101,
        permissions=frozenset({
            "payroll:read:self",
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
        for item in build_payroll_tools(context)
    }


@pytest.fixture
def payroll_history():

    return PayrollHistoryResponse(
        employee_id=101,
        items=[
            PayrollRecord(
                payroll_id=1,
                employee_id=101,
                department_id=1,
                payroll_month=date(2026, 11, 1),
                gross_pay=Decimal("60000.25"),
                deductions=Decimal("5000.10"),
                net_pay=Decimal("55000.15"),
                currency="INR",
                status="paid",
                paid_on=date(2026, 11, 30),
            )
        ],
        total=1,
        limit=20,
        offset=0,
    )


@pytest.fixture
def salary_history():

    return SalaryHistoryResponse(
        employee_id=101,
        items=[
            SalaryStructureRecord(
                salary_structure_id=1,
                employee_id=101,
                basic_salary=Decimal("30000.00"),
                hra=Decimal("15000.00"),
                other_allowances=Decimal("15000.25"),
                monthly_gross=Decimal("60000.25"),
                currency="INR",
                effective_from=date(2026, 1, 1),
                effective_to=None,
            )
        ],
        total=1,
        limit=20,
        offset=0,
    )


@pytest.fixture
def summary():

    return PayrollSummary(
        start_month=date(2026, 11, 1),
        end_month=date(2026, 11, 1),
        data_available=True,
        record_count=2,
        currency_totals=[
            PayrollCurrencyTotal(
                currency="INR",
                record_count=1,
                total_gross=Decimal("60000.25"),
                total_deductions=Decimal("5000.10"),
                total_net=Decimal("55000.15"),
            ),
            PayrollCurrencyTotal(
                currency="USD",
                record_count=1,
                total_gross=Decimal("1000.50"),
                total_deductions=Decimal("100.25"),
                total_net=Decimal("900.25"),
            ),
        ],
        status_breakdown=[],
    )


@pytest.fixture
def responses(
    payroll_history,
    salary_history,
    summary,
):

    return {
        "payroll": payroll_history,
        "salary": salary_history,
        "summary": summary,
        "departments": [
            DepartmentPayrollSummary(
                department_id=1,
                department_code="IT",
                department_name="IT & Engineering",
                summary=summary,
            )
        ],
    }


def test_payroll_tool_registry(tools):

    assert set(tools) == {
        "get_my_payroll",
        "get_employee_payroll",
        "get_my_salary",
        "get_employee_salary",
        "get_organization_payroll",
        "get_department_payroll",
    }

    forbidden = {
        "db",
        "principal",
        "context",
        "role",
        "user_id",
        "permissions",
    }

    for payroll_tool in tools.values():

        assert forbidden.isdisjoint(
            payroll_tool.args
        )


@pytest.mark.parametrize(
    "tool_name,service_name,arguments,response_key",
    [
        (
            "get_my_payroll",
            "get_my_payroll",
            PERIOD,
            "payroll",
        ),
        (
            "get_employee_payroll",
            "get_employee_payroll",
            {**PERIOD, "employee_id": 101},
            "payroll",
        ),
        (
            "get_my_salary",
            "get_my_salary",
            {},
            "salary",
        ),
        (
            "get_employee_salary",
            "get_employee_salary",
            {"employee_id": 101},
            "salary",
        ),
        (
            "get_organization_payroll",
            "get_organization_summary",
            PERIOD,
            "summary",
        ),
        (
            "get_department_payroll",
            "get_department_summaries",
            PERIOD,
            "departments",
        ),
    ],
)
def test_successful_payroll_tools(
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
        PayrollService,
        service_name,
        return_value=response,
    ) as mock_service:

        result = tools[tool_name].invoke(arguments)

        mock_service.assert_called_once()

        received = mock_service.call_args.kwargs

        assert received["db"] is context.db
        assert received["principal"] is context.principal

        if "employee_id" in arguments:

            assert (
                received["employee_id"]
                == arguments["employee_id"]
            )

        if "start_month" in arguments:

            assert received["filters"].start_month == date(
                2026, 11, 1
            )

            assert received["filters"].end_month == date(
                2026, 11, 1
            )

        if isinstance(response, list):

            assert result == [
                item.model_dump(mode="json")
                for item in response
            ]

        else:

            assert result == response.model_dump(
                mode="json"
            )

        if response_key == "payroll":

            assert result["items"][0]["net_pay"] == (
                "55000.15"
            )

        if response_key == "summary":

            assert result["currency_totals"][0][
                "total_net"
            ] == "55000.15"

            assert result["currency_totals"][1][
                "total_net"
            ] == "900.25"


@pytest.mark.parametrize(
    "tool_name,service_name,arguments",
    [
        (
            "get_my_payroll",
            "get_my_payroll",
            {**PERIOD, "start_month": "2026-11-15"},
        ),
        (
            "get_my_payroll",
            "get_my_payroll",
            {**PERIOD, "end_month": "2026-10-01"},
        ),
        (
            "get_my_payroll",
            "get_my_payroll",
            {
                "start_month": "2024-01-01",
                "end_month": "2026-01-01",
            },
        ),
        (
            "get_my_payroll",
            "get_my_payroll",
            {**PERIOD, "limit": 101},
        ),
        (
            "get_my_payroll",
            "get_my_payroll",
            {**PERIOD, "offset": -1},
        ),
        (
            "get_employee_payroll",
            "get_employee_payroll",
            {**PERIOD, "employee_id": 0},
        ),
        (
            "get_employee_salary",
            "get_employee_salary",
            {"employee_id": -1},
        ),
        (
            "get_my_salary",
            "get_my_salary",
            {"limit": 0},
        ),
        (
            "get_organization_payroll",
            "get_organization_summary",
            {**PERIOD, "department_id": 0},
        ),
        (
            "get_department_payroll",
            "get_department_summaries",
            {**PERIOD, "status": "a" * 21},
        ),
    ],
)
def test_invalid_payroll_arguments(
    tools,
    tool_name,
    service_name,
    arguments,
):

    with patch.object(
        PayrollService,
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
            "get_employee_payroll",
            {**PERIOD, "employee_id": 999},
        ),
        (
            "get_employee_salary",
            {"employee_id": 999},
        ),
        (
            "get_organization_payroll",
            PERIOD,
        ),
        (
            "get_department_payroll",
            PERIOD,
        ),
    ],
)
def test_real_service_authorization(
    tools,
    tool_name,
    arguments,
):

    repository_path = (
        "backend.app.services.payroll_service"
        ".PayrollRepository"
    )

    with patch(repository_path) as mock_repository:

        with pytest.raises(AuthorizationDenied):

            tools[tool_name].invoke(arguments)

        assert mock_repository.mock_calls == []


def test_empty_payroll_summary(tools, summary):

    empty = summary.model_copy(
        update={
            "data_available": False,
            "record_count": 0,
            "currency_totals": [],
            "status_breakdown": [],
        }
    )

    with patch.object(
        PayrollService,
        "get_organization_summary",
        return_value=empty,
    ):

        result = tools[
            "get_organization_payroll"
        ].invoke(PERIOD)

        assert result["data_available"] is False
        assert result["record_count"] == 0
        assert result["currency_totals"] == []


def test_payroll_pagination(tools, payroll_history):

    paginated = payroll_history.model_copy(
        update={
            "total": 12,
            "limit": 1,
            "offset": 2,
        }
    )

    with patch.object(
        PayrollService,
        "get_my_payroll",
        return_value=paginated,
    ) as mock_service:

        result = tools["get_my_payroll"].invoke({
            **PERIOD,
            "limit": 1,
            "offset": 2,
        })

        filters = mock_service.call_args.kwargs[
            "filters"
        ]

        assert filters.limit == 1
        assert filters.offset == 2

        assert result["total"] == 12
        assert len(result["items"]) == 1
