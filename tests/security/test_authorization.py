from typing import Annotated

import pytest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.app.api.dependencies import (
    get_current_user,
    require_permissions,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
    ensure_employee_access,
    ensure_permissions,
    has_permission,
)
from backend.app.main import authorization_error_handler
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


SELF_PERMISSION = "example:read:self"
ALL_PERMISSION = "example:read:all"


def make_principal(
    permissions=(),
    employee_id=101,
    role="employee",
):

    return AuthenticatedPrincipal(
        user_id=1,
        email="test@vertex.example",
        role=role,
        employee_id=employee_id,
        permissions=frozenset(permissions),
    )


def check_employee_access(principal, employee_id):

    ensure_employee_access(
        principal,
        employee_id,
        self_permission=SELF_PERMISSION,
        all_permission=ALL_PERMISSION,
    )


def test_permission_exists():

    principal = make_principal([SELF_PERMISSION])

    assert has_permission(
        principal,
        SELF_PERMISSION,
    )


def test_multiple_permissions_allowed():

    principal = make_principal(
        [SELF_PERMISSION, ALL_PERMISSION]
    )

    ensure_permissions(
        principal,
        SELF_PERMISSION,
        ALL_PERMISSION,
    )


def test_missing_required_permission():

    principal = make_principal([SELF_PERMISSION])

    with pytest.raises(AuthorizationDenied):

        ensure_permissions(
            principal,
            SELF_PERMISSION,
            ALL_PERMISSION,
        )


def test_empty_permission_requirement_denied():

    principal = make_principal()

    with pytest.raises(AuthorizationDenied):
        ensure_permissions(principal)


def test_employee_can_access_own_record():

    principal = make_principal([SELF_PERMISSION])

    check_employee_access(principal, 101)


def test_employee_cannot_access_another_record():

    principal = make_principal([SELF_PERMISSION])

    with pytest.raises(AuthorizationDenied):

        check_employee_access(principal, 102)


def test_all_permission_allows_other_employee():

    principal = make_principal(
        [ALL_PERMISSION],
        role="hr_manager",
    )

    check_employee_access(principal, 102)


def test_missing_employee_association():

    principal = make_principal(
        [SELF_PERMISSION],
        employee_id=None,
    )

    with pytest.raises(AuthorizationDenied):

        check_employee_access(principal, 101)


def test_admin_has_no_automatic_bypass():

    principal = make_principal(
        permissions=[],
        employee_id=None,
        role="admin",
    )

    with pytest.raises(AuthorizationDenied):

        check_employee_access(principal, 101)


def test_ownership_without_permission_denied():

    principal = make_principal(
        permissions=[],
        employee_id=101,
    )

    with pytest.raises(AuthorizationDenied):

        check_employee_access(principal, 101)


def test_invalid_employee_id_denied():

    principal = make_principal([ALL_PERMISSION])

    with pytest.raises(AuthorizationDenied):

        check_employee_access(principal, -1)


def test_wildcard_permission_not_implicitly_allowed():

    principal = make_principal(["*"])

    with pytest.raises(AuthorizationDenied):

        ensure_permissions(
            principal,
            ALL_PERMISSION,
        )


@pytest.fixture
def protected_app():

    test_app = FastAPI()

    test_app.add_exception_handler(
        AuthorizationDenied,
        authorization_error_handler,
    )

    @test_app.get("/protected")
    def protected_endpoint(
        principal: Annotated[
            AuthenticatedPrincipal,
            Depends(
                require_permissions(SELF_PERMISSION)
            ),
        ],
    ):

        return {
            "user_id": principal.user_id,
            "status": "authorized",
        }

    return test_app


def test_api_permission_granted(protected_app):

    principal = make_principal([SELF_PERMISSION])

    protected_app.dependency_overrides[
        get_current_user
    ] = lambda: principal

    with TestClient(protected_app) as client:

        response = client.get("/protected")

    assert response.status_code == 200
    assert response.json()["status"] == "authorized"


def test_api_permission_denied(protected_app):

    principal = make_principal()

    protected_app.dependency_overrides[
        get_current_user
    ] = lambda: principal

    with TestClient(protected_app) as client:

        response = client.get("/protected")

    assert response.status_code == 403

    assert response.json() == {
        "detail": (
            "You do not have permission "
            "to perform this action."
        )
    }