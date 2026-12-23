from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class PayrollPeriod(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    start_month: date
    end_month: date

    status: str | None = Field(
        default=None,
        max_length=20,
    )

    @model_validator(mode="after")
    def validate_period(self) -> Self:

        if (
            self.start_month.day != 1
            or self.end_month.day != 1
        ):

            raise ValueError(
                "Payroll months must start on the first day."
            )

        if not (
            2000 <= self.start_month.year <= 2100
            and 2000 <= self.end_month.year <= 2100
        ):

            raise ValueError("Invalid payroll year.")

        months = (
            (self.end_month.year - self.start_month.year)
            * 12
            + self.end_month.month
            - self.start_month.month
            + 1
        )

        if not 1 <= months <= 24:

            raise ValueError(
                "Payroll period must contain 1 to 24 months."
            )

        return self

    @property
    def end_exclusive(self) -> date:

        month = self.end_month.month

        return date(
            self.end_month.year + int(month == 12),
            month % 12 + 1,
            1,
        )


class PayrollHistoryQuery(PayrollPeriod):

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)


class PayrollSummaryQuery(PayrollPeriod):

    department_id: int | None = Field(
        default=None,
        gt=0,
    )


class SalaryHistoryQuery(BaseModel):

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)


class PayrollRecord(BaseModel):

    payroll_id: int
    employee_id: int
    department_id: int

    payroll_month: date

    gross_pay: Decimal
    deductions: Decimal
    net_pay: Decimal

    currency: str
    status: str

    paid_on: date | None


class PayrollHistoryResponse(BaseModel):

    employee_id: int

    items: list[PayrollRecord]

    total: int
    limit: int
    offset: int


class SalaryStructureRecord(BaseModel):

    salary_structure_id: int
    employee_id: int

    basic_salary: Decimal
    hra: Decimal
    other_allowances: Decimal
    monthly_gross: Decimal

    currency: str

    effective_from: date
    effective_to: date | None


class SalaryHistoryResponse(BaseModel):

    employee_id: int

    items: list[SalaryStructureRecord]

    total: int
    limit: int
    offset: int


class PayrollCurrencyTotal(BaseModel):

    currency: str
    record_count: int

    total_gross: Decimal
    total_deductions: Decimal
    total_net: Decimal


class PayrollStatusTotal(PayrollCurrencyTotal):

    status: str


class PayrollSummary(BaseModel):

    start_month: date
    end_month: date

    data_available: bool
    record_count: int

    currency_totals: list[PayrollCurrencyTotal]
    status_breakdown: list[PayrollStatusTotal]


class DepartmentPayrollSummary(BaseModel):

    department_id: int
    department_code: str
    department_name: str

    summary: PayrollSummary