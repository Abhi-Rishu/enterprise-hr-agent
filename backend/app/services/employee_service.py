from sqlalchemy.orm import Session

from backend.app.core.access_policies import (
    EmployeeResource,
    authorize_employee_read,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
    ensure_permissions,
)
from backend.app.core.permissions import PermissionCode
from backend.app.repositories.employee_repository import (
    EmployeeRepository,
)
from backend.app.schemas.employee import (
    DepartmentSummary,
    EmployeeDirectoryQuery,
    EmployeeDirectoryResponse,
    EmployeeProfileResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


class EmployeeNotFound(LookupError):

    """Raised when an authorized employee record is missing."""

    pass


class EmployeeService:

    @staticmethod
    def get_profile(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
    ) -> EmployeeProfileResponse:

        authorize_employee_read(
            principal=principal,
            target_employee_id=employee_id,
            resource=EmployeeResource.EMPLOYEE,
        )

        profile = EmployeeRepository.get_profile(
            db=db,
            employee_id=employee_id,
        )

        if profile is None:
            raise EmployeeNotFound(
                "Employee not found."
            )

        return profile

    @staticmethod
    def get_my_profile(
        db: Session,
        principal: AuthenticatedPrincipal,
    ) -> EmployeeProfileResponse:

        if principal.employee_id is None:
            raise AuthorizationDenied(
                "Access denied."
            )

        return EmployeeService.get_profile(
            db=db,
            principal=principal,
            employee_id=principal.employee_id,
        )

    @staticmethod
    def search_employees(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: EmployeeDirectoryQuery,
    ) -> EmployeeDirectoryResponse:

        ensure_permissions(
            principal,
            PermissionCode.EMPLOYEE_READ_ALL,
        )

        return EmployeeRepository.search_employees(
            db=db,
            filters=filters,
        )

    @staticmethod
    def get_department_summary(
        db: Session,
        principal: AuthenticatedPrincipal,
    ) -> list[DepartmentSummary]:

        ensure_permissions(
            principal,
            PermissionCode.EMPLOYEE_READ_ALL,
        )

        return (
            EmployeeRepository.get_department_summary(
                db=db,
            )
        )