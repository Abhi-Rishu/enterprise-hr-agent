from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.models import Department, Employee
from backend.app.schemas.employee import (
    DepartmentSummary,
    EmployeeDirectoryItem,
    EmployeeDirectoryQuery,
    EmployeeDirectoryResponse,
    EmployeeProfileResponse,
)


class EmployeeRepository:

    @staticmethod
    def get_profile(
        db: Session,
        employee_id: int,
    ) -> EmployeeProfileResponse | None:

        statement = select(
            Employee.id.label("employee_id"),
            Employee.employee_code,
            Employee.work_email,
            Employee.department_id,
            Employee.manager_id,
        ).where(
            Employee.id == employee_id
        )

        record = (
            db.execute(statement)
            .mappings()
            .one_or_none()
        )

        if record is None:
            return None

        return EmployeeProfileResponse(**record)

    @staticmethod
    def search_employees(
        db: Session,
        filters: EmployeeDirectoryQuery,
    ) -> EmployeeDirectoryResponse:

        conditions = []

        if filters.q:

            conditions.append(
                or_(
                    Employee.employee_code.icontains(
                        filters.q,
                        autoescape=True,
                    ),
                    Employee.work_email.icontains(
                        filters.q,
                        autoescape=True,
                    ),
                )
            )

        if filters.department_id is not None:

            conditions.append(
                Employee.department_id
                == filters.department_id
            )

        count_statement = (
            select(func.count(Employee.id))
            .join(
                Department,
                Employee.department_id
                == Department.id,
            )
            .where(*conditions)
        )

        total = db.scalar(
            count_statement
        ) or 0

        statement = (
            select(
                Employee.id.label("employee_id"),
                Employee.employee_code,
                Employee.work_email,
                Employee.department_id,
                Employee.manager_id,
                Department.code.label(
                    "department_code"
                ),
                Department.name.label(
                    "department_name"
                ),
            )
            .join(
                Department,
                Employee.department_id
                == Department.id,
            )
            .where(*conditions)
            .order_by(Employee.id)
            .offset(filters.offset)
            .limit(filters.limit)
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return EmployeeDirectoryResponse(
            items=[
                EmployeeDirectoryItem(**record)
                for record in records
            ],
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    @staticmethod
    def get_department_summary(
        db: Session,
    ) -> list[DepartmentSummary]:

        statement = (
            select(
                Department.id.label(
                    "department_id"
                ),
                Department.code.label(
                    "department_code"
                ),
                Department.name.label(
                    "department_name"
                ),
                func.count(Employee.id).label(
                    "employee_count"
                ),
            )
            .outerjoin(
                Employee,
                Employee.department_id
                == Department.id,
            )
            .group_by(
                Department.id,
                Department.code,
                Department.name,
            )
            .order_by(Department.name)
        )

        records = (
            db.execute(statement)
            .mappings()
            .all()
        )

        return [
            DepartmentSummary(**record)
            for record in records
        ]