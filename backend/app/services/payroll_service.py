from collections import defaultdict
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
from backend.app.core.permissions import PermissionCode
from backend.app.repositories.payroll_repository import (
    PayrollRepository,
)
from backend.app.schemas.payroll import (
    DepartmentPayrollSummary,
    PayrollCurrencyTotal,
    PayrollHistoryQuery,
    PayrollHistoryResponse,
    PayrollStatusTotal,
    PayrollSummary,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
    SalaryHistoryResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)


def build_payroll_summary(
    filters: PayrollSummaryQuery,
    rows,
) -> PayrollSummary:

    status_totals = [
        PayrollStatusTotal(
            currency=row["currency"],
            status=row["status"],
            record_count=row["record_count"],
            total_gross=row["total_gross"],
            total_deductions=row["total_deductions"],
            total_net=row["total_net"],
        )
        for row in rows
    ]

    status_totals.sort(
        key=lambda item: (
            item.currency,
            item.status,
        )
    )

    currency_groups = defaultdict(list)

    for item in status_totals:

        currency_groups[
            item.currency
        ].append(item)

    currency_totals = []

    for currency, items in sorted(
        currency_groups.items()
    ):

        currency_totals.append(
            PayrollCurrencyTotal(
                currency=currency,

                record_count=sum(
                    item.record_count
                    for item in items
                ),

                total_gross=sum(
                    (item.total_gross for item in items),
                    Decimal("0.00"),
                ),

                total_deductions=sum(
                    (
                        item.total_deductions
                        for item in items
                    ),
                    Decimal("0.00"),
                ),

                total_net=sum(
                    (item.total_net for item in items),
                    Decimal("0.00"),
                ),
            )
        )

    record_count = sum(
        item.record_count
        for item in currency_totals
    )

    return PayrollSummary(
        start_month=filters.start_month,
        end_month=filters.end_month,

        data_available=record_count > 0,
        record_count=record_count,

        currency_totals=currency_totals,
        status_breakdown=status_totals,
    )


class PayrollService:

    @staticmethod
    def _authorize_employee(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
    ) -> None:

        authorize_employee_read(
            principal=principal,
            target_employee_id=employee_id,
            resource=EmployeeResource.PAYROLL,
        )

        if not PayrollRepository.employee_exists(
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
    def get_employee_payroll(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
        filters: PayrollHistoryQuery,
    ) -> PayrollHistoryResponse:

        PayrollService._authorize_employee(
            db,
            principal,
            employee_id,
        )

        return PayrollRepository.get_payroll_history(
            db=db,
            employee_id=employee_id,
            filters=filters,
        )

    @staticmethod
    def get_my_payroll(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: PayrollHistoryQuery,
    ) -> PayrollHistoryResponse:

        return PayrollService.get_employee_payroll(
            db=db,
            principal=principal,
            employee_id=(
                PayrollService._own_employee_id(
                    principal
                )
            ),
            filters=filters,
        )

    @staticmethod
    def get_employee_salary(
        db: Session,
        principal: AuthenticatedPrincipal,
        employee_id: int,
        filters: SalaryHistoryQuery,
    ) -> SalaryHistoryResponse:

        PayrollService._authorize_employee(
            db,
            principal,
            employee_id,
        )

        return PayrollRepository.get_salary_history(
            db=db,
            employee_id=employee_id,
            filters=filters,
        )

    @staticmethod
    def get_my_salary(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: SalaryHistoryQuery,
    ) -> SalaryHistoryResponse:

        return PayrollService.get_employee_salary(
            db=db,
            principal=principal,
            employee_id=(
                PayrollService._own_employee_id(
                    principal
                )
            ),
            filters=filters,
        )

    @staticmethod
    def get_organization_summary(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: PayrollSummaryQuery,
    ) -> PayrollSummary:

        ensure_permissions(
            principal,
            PermissionCode.PAYROLL_READ_ALL,
        )

        rows = PayrollRepository.get_summary_rows(
            db=db,
            filters=filters,
        )

        return build_payroll_summary(
            filters,
            rows,
        )

    @staticmethod
    def get_department_summaries(
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: PayrollSummaryQuery,
    ) -> list[DepartmentPayrollSummary]:

        ensure_permissions(
            principal,
            PermissionCode.PAYROLL_READ_ALL,
        )

        rows = PayrollRepository.get_summary_rows(
            db=db,
            filters=filters,
            by_department=True,
        )

        departments = defaultdict(list)

        for row in rows:

            departments[
                row["department_id"]
            ].append(row)

        results = []

        for department_id, group in departments.items():

            first = group[0]

            results.append(
                DepartmentPayrollSummary(
                    department_id=department_id,

                    department_code=(
                        first["department_code"]
                    ),

                    department_name=(
                        first["department_name"]
                    ),

                    summary=build_payroll_summary(
                        filters,
                        group,
                    ),
                )
            )

        return sorted(
            results,
            key=lambda item: item.department_code,
        )