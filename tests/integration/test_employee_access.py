import pytest

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select

from backend.app.core.access_policies import (
    EmployeeResource,
    authorize_employee_read,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.db.session import SessionLocal
from backend.app.main import app
from backend.app.models import Employee, Role, User
from backend.app.repositories.employee_repository import (
    EmployeeRepository,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)


@pytest.fixture
def access_context(
    monkeypatch,
    committed_session_factory,
):

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr("rbac-test-secret-" + "x" * 48),
    )

    principals = {}
    tokens = {}

    with SessionLocal() as db:

        for role_name in [
            "employee",
            "hr_manager",
            "admin",
        ]:

            statement = (
                select(User.id)
                .join(Role, User.role_id == Role.id)
                .where(
                    Role.name == role_name,
                    User.is_active.is_(True),
                )
                .order_by(User.id)
            )

            if role_name == "admin":
                statement = statement.where(
                    User.employee_id.is_(None)
                )
            else:
                statement = statement.where(
                    User.employee_id.is_not(None)
                )

            user_id = db.scalars(
                statement.limit(1)
            ).first()

            assert user_id is not None, (
                f"Missing demo account: {role_name}"
            )

            principal = load_authenticated_user(
                db,
                user_id,
            )

            assert principal is not None

            principals[role_name] = principal
            session_credentials = (
            committed_session_factory(principal)
)

            tokens[role_name] = create_access_token(
                user_id=user_id,
                session_id=session_credentials.session_id,
            )

        own_employee_id = (
            principals["employee"].employee_id
        )

        other_employee_id = db.scalar(
            select(Employee.id)
            .where(Employee.id != own_employee_id)
            .order_by(Employee.id)
            .limit(1)
        )

        assert other_employee_id is not None

        missing_employee_id = db.scalar(
            select(func.max(Employee.id))
        ) + 1

    return {
        "principals": principals,
        "tokens": tokens,
        "own_id": own_employee_id,
        "other_id": other_employee_id,
        "missing_id": missing_employee_id,
    }


def auth_headers(context, role):

    return {
        "Authorization": (
            f"Bearer {context['tokens'][role]}"
        )
    }


def test_employee_own_profile(access_context):

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/employees/me",
            headers=auth_headers(
                access_context,
                "employee",
            ),
        )

    assert response.status_code == 200

    result = response.json()

    assert result["employee_id"] == (
        access_context["own_id"]
    )

    assert set(result) == {
        "employee_id",
        "employee_code",
        "work_email",
        "department_id",
        "manager_id",
    }


def test_employee_can_access_own_id(access_context):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['own_id']}",
            headers=auth_headers(
                access_context,
                "employee",
            ),
        )

    assert response.status_code == 200


def test_employee_cannot_access_another_id(access_context):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['other_id']}",
            headers=auth_headers(
                access_context,
                "employee",
            ),
        )

    assert response.status_code == 403


def test_employee_endpoint_requires_authentication():

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/employees/101"
        )

    assert response.status_code == 401


def test_hr_manager_can_access_employee(access_context):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['other_id']}",
            headers=auth_headers(
                access_context,
                "hr_manager",
            ),
        )

    assert response.status_code == 200


def test_admin_can_access_employee(access_context):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['other_id']}",
            headers=auth_headers(
                access_context,
                "admin",
            ),
        )

    assert response.status_code == 200


def test_admin_without_employee_profile(access_context):

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/employees/me",
            headers=auth_headers(
                access_context,
                "admin",
            ),
        )

    assert response.status_code == 403


def test_employee_cannot_probe_missing_record(
    access_context,
):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['missing_id']}",
            headers=auth_headers(
                access_context,
                "employee",
            ),
        )

    assert response.status_code == 403


def test_hr_manager_missing_record(access_context):

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['missing_id']}",
            headers=auth_headers(
                access_context,
                "hr_manager",
            ),
        )

    assert response.status_code == 404


def test_payroll_role_permissions(access_context):

    principals = access_context["principals"]

    authorize_employee_read(
        principals["employee"],
        access_context["own_id"],
        EmployeeResource.PAYROLL,
    )

    with pytest.raises(AuthorizationDenied):

        authorize_employee_read(
            principals["employee"],
            access_context["other_id"],
            EmployeeResource.PAYROLL,
        )

    authorize_employee_read(
        principals["hr_manager"],
        access_context["other_id"],
        EmployeeResource.PAYROLL,
    )

    with pytest.raises(AuthorizationDenied):

        authorize_employee_read(
            principals["admin"],
            access_context["other_id"],
            EmployeeResource.PAYROLL,
        )


def test_attendance_and_leave_permissions(access_context):

    principals = access_context["principals"]

    for resource in [
        EmployeeResource.ATTENDANCE,
        EmployeeResource.LEAVE,
    ]:

        authorize_employee_read(
            principals["employee"],
            access_context["own_id"],
            resource,
        )

        with pytest.raises(AuthorizationDenied):

            authorize_employee_read(
                principals["employee"],
                access_context["other_id"],
                resource,
            )

        authorize_employee_read(
            principals["hr_manager"],
            access_context["other_id"],
            resource,
        )

        with pytest.raises(AuthorizationDenied):

            authorize_employee_read(
                principals["admin"],
                access_context["other_id"],
                resource,
            )


def test_denied_request_does_not_query_employee_repository(
    access_context,
    monkeypatch,
):

    def unexpected_query(*args, **kwargs):

        pytest.fail(
            "Unauthorized request reached repository."
        )

    monkeypatch.setattr(
        EmployeeRepository,
        "get_profile",
        staticmethod(unexpected_query),
    )

    with TestClient(app) as client:

        response = client.get(
            f"/api/v1/employees/{access_context['other_id']}",
            headers=auth_headers(
                access_context,
                "employee",
            ),
        )

    assert response.status_code == 403