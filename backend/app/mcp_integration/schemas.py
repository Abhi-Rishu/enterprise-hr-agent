from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from backend.app.schemas.attendance import (
    AttendancePeriod,
)

from backend.app.schemas.payroll import (
    PayrollHistoryQuery,
    SalaryHistoryQuery,
)

from backend.app.schemas.leave import (
    LeaveYearQuery,
    LeaveRequestQuery,
)


class MCPErrorCode(StrEnum):

    ACCESS_DENIED = "ACCESS_DENIED"

    INVALID_ARGUMENTS = "INVALID_ARGUMENTS"

    NOT_FOUND = "NOT_FOUND"

    TOOL_ERROR = "TOOL_ERROR"


class MCPToolResponse(BaseModel):

    success: bool

    data: dict[str, Any] | None = None

    error_code: MCPErrorCode | None = None

    message: str | None = None


class EmployeeAttendanceInput(AttendancePeriod):

    employee_id: int = Field(gt=0)


class EmployeePayrollInput(PayrollHistoryQuery):

    employee_id: int = Field(gt=0)


class EmployeeSalaryInput(SalaryHistoryQuery):

    employee_id: int = Field(gt=0)


class EmployeeLeaveYearInput(LeaveYearQuery):

    employee_id: int = Field(gt=0)


class EmployeeLeaveRequestInput(LeaveRequestQuery):

    employee_id: int = Field(gt=0)