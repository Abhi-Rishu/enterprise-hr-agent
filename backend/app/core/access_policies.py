from enum import StrEnum

from backend.app.core.authorization import (
    AuthorizationDenied,
    ensure_employee_access,
)
from backend.app.core.permissions import PermissionCode
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


class EmployeeResource(StrEnum):

    EMPLOYEE = "employee"
    ATTENDANCE = "attendance"
    PAYROLL = "payroll"
    LEAVE = "leave"


READ_PERMISSIONS = {
    EmployeeResource.EMPLOYEE: (
        PermissionCode.EMPLOYEE_READ_SELF,
        PermissionCode.EMPLOYEE_READ_ALL,
    ),
    EmployeeResource.ATTENDANCE: (
        PermissionCode.ATTENDANCE_READ_SELF,
        PermissionCode.ATTENDANCE_READ_ALL,
    ),
    EmployeeResource.PAYROLL: (
        PermissionCode.PAYROLL_READ_SELF,
        PermissionCode.PAYROLL_READ_ALL,
    ),
    EmployeeResource.LEAVE: (
        PermissionCode.LEAVE_READ_SELF,
        PermissionCode.LEAVE_READ_ALL,
    ),
}


def authorize_employee_read(
    principal: AuthenticatedPrincipal,
    target_employee_id: int,
    resource: EmployeeResource,
) -> None:

    permissions = READ_PERMISSIONS.get(resource)

    if permissions is None:
        raise AuthorizationDenied("Access denied.")

    self_permission, all_permission = permissions

    ensure_employee_access(
        principal,
        target_employee_id,
        self_permission=self_permission,
        all_permission=all_permission,
    )