from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import (
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
)
from backend.app.schemas.leave import (
    LeaveBalanceItem,
    LeaveRequestItem,
    LeaveRequestQuery,
    LeaveRequestResponse,
    LeaveSummaryItem,
)


class LeaveRepository:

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
    def get_balances(
        db: Session,
        employee_id: int,
        leave_year: int,
    ) -> list[LeaveBalanceItem]:

        statement = (
            select(
                LeaveType.id.label(
                    "leave_type_id"
                ),
                LeaveType.code.label(
                    "leave_type_code"
                ),
                LeaveType.name.label(
                    "leave_type_name"
                ),
                LeaveType.is_paid,

                LeaveBalance.allocated_days,
                LeaveBalance.used_days,
                LeaveBalance.reserved_days,
                LeaveBalance.available_days,
            )
            .join(
                LeaveBalance,
                LeaveBalance.leave_type_id
                == LeaveType.id,
            )
            .where(
                LeaveBalance.employee_id == employee_id,
                LeaveBalance.leave_year == leave_year,
            )
            .order_by(LeaveType.code)
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return [
            LeaveBalanceItem(**record)
            for record in records
        ]

    @staticmethod
    def get_requests(
        db: Session,
        employee_id: int,
        filters: LeaveRequestQuery,
    ) -> LeaveRequestResponse:

        conditions = [
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.leave_year == filters.leave_year,
        ]

        if filters.status:

            conditions.append(
                func.lower(
                    func.trim(LeaveRequest.status)
                ) == filters.status.lower()
            )

        total = db.scalar(
            select(
                func.count(LeaveRequest.id)
            ).where(*conditions)
        ) or 0

        statement = (
            select(
                LeaveRequest.id.label(
                    "request_id"
                ),
                LeaveRequest.employee_id,

                LeaveType.id.label(
                    "leave_type_id"
                ),
                LeaveType.code.label(
                    "leave_type_code"
                ),
                LeaveType.name.label(
                    "leave_type_name"
                ),

                LeaveRequest.leave_year,
                LeaveRequest.start_date,
                LeaveRequest.end_date,
                LeaveRequest.requested_days,
                LeaveRequest.status,
                LeaveRequest.decided_at,
            )
            .join(
                LeaveType,
                LeaveRequest.leave_type_id
                == LeaveType.id,
            )
            .where(*conditions)
            .order_by(
                LeaveRequest.start_date.desc(),
                LeaveRequest.id.desc(),
            )
            .offset(filters.offset)
            .limit(filters.limit)
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return LeaveRequestResponse(
            employee_id=employee_id,
            leave_year=filters.leave_year,

            items=[
                LeaveRequestItem(**record)
                for record in records
            ],

            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    @staticmethod
    def get_organization_summary(
        db: Session,
        leave_year: int,
    ) -> list[LeaveSummaryItem]:

        status_expression = func.lower(
            func.trim(LeaveRequest.status)
        )

        statement = (
            select(
                LeaveType.id.label(
                    "leave_type_id"
                ),
                LeaveType.code.label(
                    "leave_type_code"
                ),
                LeaveType.name.label(
                    "leave_type_name"
                ),

                status_expression.label("status"),

                func.count(
                    LeaveRequest.id
                ).label("request_count"),

                func.coalesce(
                    func.sum(
                        LeaveRequest.requested_days
                    ),
                    0,
                ).label("requested_days"),
            )
            .select_from(LeaveRequest)
            .join(
                LeaveType,
                LeaveRequest.leave_type_id
                == LeaveType.id,
            )
            .where(
                LeaveRequest.leave_year == leave_year
            )
            .group_by(
                LeaveType.id,
                LeaveType.code,
                LeaveType.name,
                status_expression,
            )
            .order_by(
                LeaveType.code,
                status_expression,
            )
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return [
            LeaveSummaryItem(**record)
            for record in records
        ]