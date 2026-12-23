from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import (
    Department,
    Employee,
    Payroll,
    SalaryStructure,
)
from backend.app.schemas.payroll import (
    PayrollHistoryQuery,
    PayrollHistoryResponse,
    PayrollPeriod,
    PayrollRecord,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
    SalaryHistoryResponse,
    SalaryStructureRecord,
)


class PayrollRepository:

    @staticmethod
    def employee_exists(
        db: Session,
        employee_id: int,
    ) -> bool:

        return db.scalar(
            select(Employee.id).where(
                Employee.id == employee_id
            )
        ) is not None

    @staticmethod
    def _period_conditions(
        filters: PayrollPeriod,
    ):

        conditions = [
            Payroll.payroll_month >= filters.start_month,
            Payroll.payroll_month < filters.end_exclusive,
        ]

        if filters.status:

            conditions.append(
                func.lower(
                    func.trim(Payroll.status)
                ) == filters.status.lower()
            )

        return conditions

    @staticmethod
    def get_payroll_history(
        db: Session,
        employee_id: int,
        filters: PayrollHistoryQuery,
    ) -> PayrollHistoryResponse:

        conditions = [
            *PayrollRepository._period_conditions(
                filters
            ),
            Payroll.employee_id == employee_id,
        ]

        total = db.scalar(
            select(func.count(Payroll.id))
            .where(*conditions)
        ) or 0

        statement = (
            select(
                Payroll.id.label("payroll_id"),
                Payroll.employee_id,
                Payroll.department_id,
                Payroll.payroll_month,
                Payroll.gross_pay,
                Payroll.deductions,
                Payroll.net_pay,
                Payroll.currency,
                Payroll.status,
                Payroll.paid_on,
            )
            .where(*conditions)
            .order_by(
                Payroll.payroll_month.desc(),
                Payroll.id.desc(),
            )
            .offset(filters.offset)
            .limit(filters.limit)
        )

        rows = db.execute(
            statement
        ).mappings().all()

        return PayrollHistoryResponse(
            employee_id=employee_id,
            items=[
                PayrollRecord(**row)
                for row in rows
            ],
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    @staticmethod
    def get_salary_history(
        db: Session,
        employee_id: int,
        filters: SalaryHistoryQuery,
    ) -> SalaryHistoryResponse:

        condition = (
            SalaryStructure.employee_id == employee_id
        )

        total = db.scalar(
            select(
                func.count(SalaryStructure.id)
            ).where(condition)
        ) or 0

        statement = (
            select(
                SalaryStructure.id.label(
                    "salary_structure_id"
                ),
                SalaryStructure.employee_id,
                SalaryStructure.basic_salary,
                SalaryStructure.hra,
                SalaryStructure.other_allowances,
                SalaryStructure.monthly_gross,
                SalaryStructure.currency,
                SalaryStructure.effective_from,
                SalaryStructure.effective_to,
            )
            .where(condition)
            .order_by(
                SalaryStructure.effective_from.desc(),
                SalaryStructure.id.desc(),
            )
            .offset(filters.offset)
            .limit(filters.limit)
        )

        rows = db.execute(
            statement
        ).mappings().all()

        return SalaryHistoryResponse(
            employee_id=employee_id,
            items=[
                SalaryStructureRecord(**row)
                for row in rows
            ],
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    @staticmethod
    def get_summary_rows(
        db: Session,
        filters: PayrollSummaryQuery,
        by_department: bool = False,
    ):

        currency_expression = func.upper(
            func.trim(Payroll.currency)
        )

        status_expression = func.lower(
            func.trim(Payroll.status)
        )

        groups = [
            currency_expression,
            status_expression,
        ]

        columns = [
            currency_expression.label("currency"),
            status_expression.label("status"),

            func.count(Payroll.id).label(
                "record_count"
            ),

            func.sum(Payroll.gross_pay).label(
                "total_gross"
            ),

            func.sum(Payroll.deductions).label(
                "total_deductions"
            ),

            func.sum(Payroll.net_pay).label(
                "total_net"
            ),
        ]

        conditions = (
            PayrollRepository._period_conditions(
                filters
            )
        )

        if filters.department_id is not None:

            conditions.append(
                Payroll.department_id
                == filters.department_id
            )

        if by_department:

            columns.extend([
                Department.id.label(
                    "department_id"
                ),
                Department.code.label(
                    "department_code"
                ),
                Department.name.label(
                    "department_name"
                ),
            ])

            groups.extend([
                Department.id,
                Department.code,
                Department.name,
            ])

        statement = select(
            *columns
        ).select_from(Payroll)

        if by_department:

            statement = statement.join(
                Department,
                Payroll.department_id
                == Department.id,
            )

        statement = (
            statement
            .where(*conditions)
            .group_by(*groups)
        )

        return (
            db.execute(statement)
            .mappings()
            .all()
        )