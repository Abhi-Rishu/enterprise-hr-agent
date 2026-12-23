from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class LeaveYearQuery(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    leave_year: int = Field(
        ge=2000,
        le=2100,
    )


class LeaveRequestQuery(LeaveYearQuery):

    status: str | None = Field(
        default=None,
        max_length=20,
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


class LeaveBalanceItem(BaseModel):

    leave_type_id: int
    leave_type_code: str
    leave_type_name: str

    is_paid: bool

    allocated_days: Decimal
    used_days: Decimal
    reserved_days: Decimal
    available_days: Decimal


class LeaveBalanceResponse(BaseModel):

    employee_id: int
    leave_year: int

    data_available: bool

    balances: list[LeaveBalanceItem]


class LeaveRequestItem(BaseModel):

    request_id: int
    employee_id: int

    leave_type_id: int
    leave_type_code: str
    leave_type_name: str

    leave_year: int

    start_date: date
    end_date: date

    requested_days: Decimal

    status: str
    decided_at: datetime | None


class LeaveRequestResponse(BaseModel):

    employee_id: int
    leave_year: int

    items: list[LeaveRequestItem]

    total: int
    limit: int
    offset: int


class LeaveSummaryItem(BaseModel):

    leave_type_id: int
    leave_type_code: str
    leave_type_name: str

    status: str

    request_count: int
    requested_days: Decimal


class LeaveOrganizationSummary(BaseModel):

    leave_year: int

    total_requests: int
    total_requested_days: Decimal

    breakdown: list[LeaveSummaryItem]