from datetime import date, datetime
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    model_validator,
)


class AttendancePeriod(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_period(self) -> Self:

        if self.end_date < self.start_date:

            raise ValueError(
                "end_date must not precede start_date."
            )

        if (
            self.end_date - self.start_date
        ).days > 365:

            raise ValueError(
                "Date range cannot exceed 366 days."
            )

        return self


class AttendanceRecord(BaseModel):

    work_date: date
    status: str

    check_in: datetime | None
    check_out: datetime | None

    scheduled_minutes: int
    worked_minutes: int


class AttendanceSummary(BaseModel):

    start_date: date
    end_date: date

    data_available: bool

    recorded_employee_days: int
    scheduled_employee_days: int
    worked_employee_days: int
    absent_employee_days: int

    total_scheduled_minutes: int
    total_worked_minutes: int

    worked_day_rate_percent: float | None
    absenteeism_rate_percent: float | None

    status_counts: dict[str, int]


class EmployeeAttendanceReport(BaseModel):

    employee_id: int
    summary: AttendanceSummary
    records: list[AttendanceRecord]


class DepartmentAttendanceSummary(BaseModel):

    department_id: int
    department_code: str
    department_name: str

    summary: AttendanceSummary