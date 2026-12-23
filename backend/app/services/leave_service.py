from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.access_policies import (
    EmployeeResource,
    authorize_employee_read,
)
from backend.app.core.authorization import (
    AuthorizationDenied,
    ensure_permissions,
)
from backend.app.core.permissions import (
    PermissionCode,
)
from backend.app.repositories.leave_repository import (
    LeaveRepository,
)
from backend.app.schemas.leave import (
    LeaveBalanceResponse,
    LeaveOrganizationSummary,
    LeaveRequestQuery,
    LeaveRequestResponse,
    LeaveYearQuery,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)


class LeaveService:

    @staticmethod
    def _authorize_employee(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
    ) -> None:

        authorize_employee_read(
            principal=principal,
            target_employee_id=employee_id,
            resource=EmployeeResource.LEAVE,
        )

        if not LeaveRepository.employee_exists(
            db,
            employee_id,
        ):

            raise EmployeeNotFound(
                "Employee not found."
            )

    @staticmethod
    def _own_employee_id(
        principal: AuthenticatedPrincipal,
    ) -> int:

        if principal.employee_id is None:

            raise AuthorizationDenied(
                "Access denied."
            )

        return principal.employee_id

    @staticmethod
    def get_employee_balances(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
        filters: LeaveYearQuery,
    ) -> LeaveBalanceResponse:

        LeaveService._authorize_employee(
            db,
            principal,
            employee_id,
        )

        balances = LeaveRepository.get_balances(
            db=db,
            employee_id=employee_id,
            leave_year=filters.leave_year,
        )

        return LeaveBalanceResponse(
            employee_id=employee_id,
            leave_year=filters.leave_year,
            data_available=bool(balances),
            balances=balances,
        )

    @staticmethod
    def get_my_balances(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: LeaveYearQuery,
    ) -> LeaveBalanceResponse:

        return LeaveService.get_employee_balances(
            db=db,
            principal=principal,
            employee_id=(
                LeaveService._own_employee_id(
                    principal
                )
            ),
            filters=filters,
        )

    @staticmethod
    def get_employee_requests(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
        filters: LeaveRequestQuery,
    ) -> LeaveRequestResponse:

        LeaveService._authorize_employee(
            db,
            principal,
            employee_id,
        )

        return LeaveRepository.get_requests(
            db=db,
            employee_id=employee_id,
            filters=filters,
        )

    @staticmethod
    def get_my_requests(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: LeaveRequestQuery,
    ) -> LeaveRequestResponse:

        return LeaveService.get_employee_requests(
            db=db,
            principal=principal,
            employee_id=(
                LeaveService._own_employee_id(
                    principal
                )
            ),
            filters=filters,
        )

    @staticmethod
    def get_organization_summary(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: LeaveYearQuery,
    ) -> LeaveOrganizationSummary:

        ensure_permissions(
            principal,
            PermissionCode.LEAVE_READ_ALL,
        )

        items = LeaveRepository.get_organization_summary(
            db=db,
            leave_year=filters.leave_year,
        )

        return LeaveOrganizationSummary(
            leave_year=filters.leave_year,

            total_requests=sum(
                item.request_count
                for item in items
            ),

            total_requested_days=sum(
                (
                    item.requested_days
                    for item in items
                ),
                Decimal("0.00"),
            ),

            breakdown=items,
        )