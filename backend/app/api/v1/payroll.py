from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query,
    Response,
)
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_current_user
from backend.app.db.session import get_db
from backend.app.schemas.payroll import (
    DepartmentPayrollSummary,
    PayrollHistoryQuery,
    PayrollHistoryResponse,
    PayrollSummary,
    PayrollSummaryQuery,
    SalaryHistoryQuery,
    SalaryHistoryResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)
from backend.app.services.payroll_service import (
    PayrollService,
)


router = APIRouter(
    prefix="/payroll",
    tags=["Payroll"],
)


def execute_read(
    response: Response,
    operation,
    *args,
):

    try:

        result = operation(*args)

    except EmployeeNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/me/history",
    response_model=PayrollHistoryResponse,
)
def get_my_payroll(
    filters: Annotated[
        PayrollHistoryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_my_payroll,
        db,
        principal,
        filters,
    )


@router.get(
    "/employees/{employee_id}/history",
    response_model=PayrollHistoryResponse,
)
def get_employee_payroll(
    employee_id: Annotated[int, Path(gt=0)],
    filters: Annotated[
        PayrollHistoryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_employee_payroll,
        db,
        principal,
        employee_id,
        filters,
    )


@router.get(
    "/me/salary",
    response_model=SalaryHistoryResponse,
)
def get_my_salary(
    filters: Annotated[
        SalaryHistoryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_my_salary,
        db,
        principal,
        filters,
    )


@router.get(
    "/employees/{employee_id}/salary",
    response_model=SalaryHistoryResponse,
)
def get_employee_salary(
    employee_id: Annotated[int, Path(gt=0)],
    filters: Annotated[
        SalaryHistoryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_employee_salary,
        db,
        principal,
        employee_id,
        filters,
    )


@router.get(
    "/summary",
    response_model=PayrollSummary,
)
def get_organization_summary(
    filters: Annotated[
        PayrollSummaryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_organization_summary,
        db,
        principal,
        filters,
    )


@router.get(
    "/departments",
    response_model=list[DepartmentPayrollSummary],
)
def get_department_summaries(
    filters: Annotated[
        PayrollSummaryQuery,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    return execute_read(
        response,
        PayrollService.get_department_summaries,
        db,
        principal,
        filters,
    )