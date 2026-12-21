from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


class AuthorizationDenied(PermissionError):

    """Raised when an authenticated user lacks access."""

    pass


def has_permission(
    principal: AuthenticatedPrincipal,
    permission: str,
) -> bool:

    return permission in principal.permissions


def ensure_permissions(
    principal: AuthenticatedPrincipal,
    *required_permissions: str,
) -> None:

    if not required_permissions:
        raise AuthorizationDenied("Access denied.")

    if not all(
        has_permission(principal, permission)
        for permission in required_permissions
    ):
        raise AuthorizationDenied("Access denied.")


def ensure_employee_access(
    principal: AuthenticatedPrincipal,
    target_employee_id: int,
    *,
    self_permission: str,
    all_permission: str,
) -> None:

    if (
        type(target_employee_id) is not int
        or target_employee_id <= 0
    ):
        raise AuthorizationDenied("Access denied.")

    # Access to all employees.
    if has_permission(principal, all_permission):
        return

    # Access to the user's own employee records.
    if (
        principal.employee_id is not None
        and principal.employee_id == target_employee_id
        and has_permission(principal, self_permission)
    ):
        return

    # Deny access by default.
    raise AuthorizationDenied("Access denied.")