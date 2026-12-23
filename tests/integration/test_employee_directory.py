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
from backend.app.models import Department, Employee, Role, User
from backend.app.repositories.employee_repository import (
    EmployeeRepository,
)
from backend.app.schemas.employee import (
    EmployeeDirectoryQuery,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)
from backend.app.services.employee_service import (
    EmployeeService,
)


@pytest.fixture
def directory_context():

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

        yield {
            "db": db,
            "principals": principals,
        }


def search(context, role, **filters):

    return EmployeeService.search_employees(
        db=context["db"],
        principal=context["principals"][role],
        filters=EmployeeDirectoryQuery(
            **filters
        ),
    )


def test_hr_manager_directory_access(
    directory_context,
):

    result = search(
        directory_context,
        "hr_manager",
        limit=10,
    )

    assert len(result.items) == 10

    assert result.total == 1000


def test_admin_directory_access(
    directory_context,
):

    result = search(
        directory_context,
        "admin",
        limit=5,
    )

    assert len(result.items) == 5

    assert result.total == 1000


def test_employee_directory_denied(
    directory_context,
    monkeypatch,
):

    def unexpected_query(*args, **kwargs):

        pytest.fail(
            "Unauthorized directory query."
        )

    monkeypatch.setattr(
        EmployeeRepository,
        "search_employees",
        staticmethod(unexpected_query),
    )

    with pytest.raises(AuthorizationDenied):

        search(
            directory_context,
            "employee",
        )


def test_directory_pagination(
    directory_context,
):

    first = search(
        directory_context,
        "hr_manager",
        limit=10,
        offset=0,
    )

    second = search(
        directory_context,
        "hr_manager",
        limit=10,
        offset=10,
    )

    first_ids = {
        item.employee_id
        for item in first.items
    }

    second_ids = {
        item.employee_id
        for item in second.items
    }

    assert len(first_ids) == 10
    assert len(second_ids) == 10
    assert first_ids.isdisjoint(second_ids)
    assert first.total == second.total


def test_department_filter(
    directory_context,
):

    db = directory_context["db"]

    department_id = db.scalar(
        select(Employee.department_id)
        .order_by(Employee.id)
        .limit(1)
    )

    result = search(
        directory_context,
        "hr_manager",
        department_id=department_id,
    )

    assert result.total > 0

    assert all(
        item.department_id == department_id
        for item in result.items
    )


def test_case_insensitive_employee_search(
    directory_context,
):

    result = search(
        directory_context,
        "hr_manager",
        q="emp0101",
    )

    assert result.total == 1

    assert result.items[0].employee_code == (
        "EMP0101"
    )


def test_search_wildcards_are_literal(
    directory_context,
):

    result = search(
        directory_context,
        "hr_manager",
        q="%",
    )

    assert result.total < 1000

    assert all(
        "%" in item.employee_code
        or "%" in item.work_email
        for item in result.items
    )


def test_department_employee_totals(
    directory_context,
):

    db = directory_context["db"]

    summaries = (
        EmployeeService.get_department_summary(
            db=db,
            principal=(
                directory_context["principals"]
                ["hr_manager"]
            ),
        )
    )

    department_count = db.scalar(
        select(func.count(Department.id))
    )

    assert len(summaries) == department_count

    assert sum(
        item.employee_count
        for item in summaries
    ) == 1000


def test_employee_department_summary_denied(
    directory_context,
):

    with pytest.raises(AuthorizationDenied):

        EmployeeService.get_department_summary(
            db=directory_context["db"],
            principal=(
                directory_context["principals"]
                ["employee"]
            ),
        )


def test_invalid_directory_filters():

    for filters in [
        {"limit": 101},
        {"limit": 0},
        {"offset": -1},
        {"department_id": 0},
        {"q": "x" * 101},
    ]:

        with pytest.raises(ValidationError):

            EmployeeDirectoryQuery(
                **filters
            )


def test_directory_api_authorization(
    directory_context,
    committed_session_factory,
    monkeypatch,
):

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr(
            "directory-test-secret-" + "x" * 48
        ),
    )

    tokens = {}

    for role in ["hr_manager", "employee"]:

        principal = (
            directory_context["principals"][role]
        )

        session = committed_session_factory(
            principal
        )

        tokens[role] = create_access_token(
            user_id=principal.user_id,
            session_id=session.session_id,
        )

    with TestClient(app) as client:

        allowed = client.get(
            "/api/v1/employees?limit=5",
            headers={
                "Authorization": (
                    f"Bearer {tokens['hr_manager']}"
                )
            },
        )

        denied = client.get(
            "/api/v1/employees?limit=5",
            headers={
                "Authorization": (
                    f"Bearer {tokens['employee']}"
                )
            },
        )

    assert allowed.status_code == 200

    assert len(
        allowed.json()["items"]
    ) == 5

    assert denied.status_code == 403