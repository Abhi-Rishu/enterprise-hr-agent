from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Employee
from backend.app.schemas.employee import (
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