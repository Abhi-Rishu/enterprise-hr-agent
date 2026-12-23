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

from backend.app.api.dependencies import (
    get_current_user,
)
from backend.app.db.session import get_db
from backend.app.schemas.leave import (
    LeaveBalanceResponse,
    LeaveOrganizationSummary,
    LeaveRequestQuery,
    LeaveRequestResponse,
    LeaveYearQuery,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)
from backend.app.services.leave_service import (
    LeaveService,
)


router = APIRouter(
    prefix="/leave",
    tags=["Leave Management"],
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
    "/me/balances",
    response_model=LeaveBalanceResponse,
)
def get_my_balances(
    filters: Annotated[
        LeaveYearQuery,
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
        LeaveService.get_my_balances,
        db,
        principal,
        filters,
    )


@router.get(
    "/employees/{employee_id}/balances",
    response_model=LeaveBalanceResponse,
)
def get_employee_balances(
    employee_id: Annotated[int, Path(gt=0)],
    filters: Annotated[
        LeaveYearQuery,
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
        LeaveService.get_employee_balances,
        db,
        principal,
        employee_id,
        filters,
    )


@router.get(
    "/me/requests",
    response_model=LeaveRequestResponse,
)
def get_my_requests(
    filters: Annotated[
        LeaveRequestQuery,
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
        LeaveService.get_my_requests,
        db,
        principal,
        filters,
    )


@router.get(
    "/employees/{employee_id}/requests",
    response_model=LeaveRequestResponse,
)
def get_employee_requests(
    employee_id: Annotated[int, Path(gt=0)],
    filters: Annotated[
        LeaveRequestQuery,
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
        LeaveService.get_employee_requests,
        db,
        principal,
        employee_id,
        filters,
    )


@router.get(
    "/summary",
    response_model=LeaveOrganizationSummary,
)
def get_organization_summary(
    filters: Annotated[
        LeaveYearQuery,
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
        LeaveService.get_organization_summary,
        db,
        principal,
        filters,
    )