from pydantic import BaseModel


class EmployeeProfileResponse(BaseModel):

    employee_id: int
    employee_code: str
    work_email: str
    department_id: int
    manager_id: int | None