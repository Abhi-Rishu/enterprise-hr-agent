
from unittest.mock import MagicMock, patch

import pytest

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.agents.tools.employee_tools import (
    build_employee_tools,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.schemas.employee import (
    DepartmentSummary,
    EmployeeDirectoryResponse,
    EmployeeProfileResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


SERVICE_PATH = (
    "backend.app.agents.tools.employee_tools"
    ".EmployeeService"
)


@pytest.fixture
def principal():
    return AuthenticatedPrincipal(
        user_id=1,
        email="employee@workforceiq.com",
        role="employee",
        employee_id=101,
        permissions=frozenset({
            "employee:read:self"
        }),
    )


@pytest.fixture
def context(principal):
    return AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )


@pytest.fixture
def tools(context):
    return {
        item.name: item
        for item in build_employee_tools(context)
    }


@pytest.fixture
def profile():
    return EmployeeProfileResponse(
        employee_id=101,
        employee_code="EMP0101",
        work_email="employee@workforceiq.com",
        department_id=1,
        manager_id=None,
    )


def test_employee_tools_registered(tools):

    assert set(tools) == {
        "get_my_profile",
        "get_employee_profile",
        "search_employees",
        "get_department_summary",
    }


def test_tools_do_not_expose_security_context(tools):

    forbidden = {
        "db",
        "principal",
        "context",
        "user_id",
        "role",
        "permissions",
    }

    for employee_tool in tools.values():

        arguments = set(employee_tool.args)

        assert forbidden.isdisjoint(arguments)


def test_my_profile_has_no_arguments(tools):

    assert tools["get_my_profile"].args == {}


def test_get_my_profile(
    tools,
    context,
    profile,
):

    with patch(
        f"{SERVICE_PATH}.get_my_profile"
    ) as mock_service:

        mock_service.return_value = profile

        result = tools["get_my_profile"].invoke({})

        assert result["employee_id"] == 101
        assert result["employee_code"] == "EMP0101"

        mock_service.assert_called_once_with(
            db=context.db,
            principal=context.principal,
        )


def test_get_employee_profile(
    tools,
    context,
    profile,
):

    with patch(
        f"{SERVICE_PATH}.get_profile"
    ) as mock_service:

        mock_service.return_value = profile

        result = tools[
            "get_employee_profile"
        ].invoke({
            "employee_id": 101,
        })

        assert result["employee_id"] == 101

        mock_service.assert_called_once_with(
            db=context.db,
            principal=context.principal,
            employee_id=101,
        )


@pytest.mark.parametrize(
    "employee_id",
    [0, -1, -100],
)
def test_invalid_employee_id(
    tools,
    employee_id,
):

    with patch(
        f"{SERVICE_PATH}.get_profile"
    ) as mock_service:

        with pytest.raises(ValueError):

            tools["get_employee_profile"].invoke({
                "employee_id": employee_id,
            })

        mock_service.assert_not_called()


def test_unauthorized_profile_access(
    tools,
    context,
):

    with patch(
        f"{SERVICE_PATH}.get_profile"
    ) as mock_service:

        mock_service.side_effect = (
            AuthorizationDenied("Access denied.")
        )

        with pytest.raises(AuthorizationDenied):

            tools["get_employee_profile"].invoke({
                "employee_id": 999,
            })

        mock_service.assert_called_once_with(
            db=context.db,
            principal=context.principal,
            employee_id=999,
        )


def test_search_employees(tools, context):

    with patch(
        f"{SERVICE_PATH}.search_employees"
    ) as mock_service:

        mock_service.return_value = (
            EmployeeDirectoryResponse(
                items=[],
                total=0,
                limit=10,
                offset=0,
            )
        )

        result = tools["search_employees"].invoke({
            "query": "Engineering",
            "department_id": 1,
            "limit": 10,
            "offset": 0,
        })

        assert result["total"] == 0

        mock_service.assert_called_once()

        arguments = mock_service.call_args.kwargs

        assert arguments["db"] is context.db
        assert arguments["principal"] is context.principal

        filters = arguments["filters"]

        assert filters.q == "Engineering"
        assert filters.department_id == 1
        assert filters.limit == 10
        assert filters.offset == 0


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"offset": 10001},
        {"department_id": 0},
        {"query": "a" * 101},
    ],
)
def test_invalid_search_arguments(
    tools,
    arguments,
):

    with patch(
        f"{SERVICE_PATH}.search_employees"
    ) as mock_service:

        with pytest.raises(ValidationError):

            tools["search_employees"].invoke(
                arguments
            )

        mock_service.assert_not_called()


def test_unauthorized_directory_access(tools):

    with patch(
        f"{SERVICE_PATH}.search_employees"
    ) as mock_service:

        mock_service.side_effect = (
            AuthorizationDenied("Access denied.")
        )

        with pytest.raises(AuthorizationDenied):

            tools["search_employees"].invoke({
                "query": "Engineering",
            })


def test_department_summary(tools, context):

    with patch(
        f"{SERVICE_PATH}.get_department_summary"
    ) as mock_service:

        mock_service.return_value = [
            DepartmentSummary(
                department_id=1,
                department_code="IT",
                department_name="Information Technology",
                employee_count=150,
            )
        ]

        result = tools[
            "get_department_summary"
        ].invoke({})

        assert len(result) == 1
        assert result[0]["employee_count"] == 150

        mock_service.assert_called_once_with(
            db=context.db,
            principal=context.principal,
        )


def test_unauthorized_department_summary(tools):

    with patch(
        f"{SERVICE_PATH}.get_department_summary"
    ) as mock_service:

        mock_service.side_effect = (
            AuthorizationDenied("Access denied.")
        )

        with pytest.raises(AuthorizationDenied):

            tools["get_department_summary"].invoke({})


def test_llm_cannot_override_principal(
    tools,
    context,
    profile,
):

    with patch(
        f"{SERVICE_PATH}.get_profile"
    ) as mock_service:

        mock_service.return_value = profile

        try:

            tools["get_employee_profile"].invoke({
                "employee_id": 101,
                "user_id": 999,
                "role": "admin",
                "principal": {
                    "user_id": 999,
                    "role": "admin",
                },
            })

        except ValidationError:

            mock_service.assert_not_called()

        else:

            mock_service.assert_called_once_with(
                db=context.db,
                principal=context.principal,
                employee_id=101,
            )
