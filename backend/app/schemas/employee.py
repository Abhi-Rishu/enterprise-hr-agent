from pydantic import BaseModel, ConfigDict, Field


class EmployeeProfileResponse(BaseModel):

    employee_id: int
    employee_code: str
    work_email: str
    department_id: int
    manager_id: int | None


class EmployeeDirectoryQuery(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    q: str | None = Field(
        default=None,
        max_length=100,
    )

    department_id: int | None = Field(
        default=None,
        gt=0,
    )

    limit: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    offset: int = Field(
        default=0,
        ge=0,
        le=10000,
    )


class EmployeeDirectoryItem(
    EmployeeProfileResponse
):

    department_code: str
    department_name: str


class EmployeeDirectoryResponse(BaseModel):

    items: list[EmployeeDirectoryItem]
    total: int
    limit: int
    offset: int


class DepartmentSummary(BaseModel):

    department_id: int
    department_code: str
    department_name: str
    employee_count: int