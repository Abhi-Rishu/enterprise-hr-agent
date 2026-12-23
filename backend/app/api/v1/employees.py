from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Response,
)
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_current_user
from backend.app.db.session import get_db
from backend.app.schemas.employee import (
    EmployeeProfileResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
    EmployeeService,
)
from fastapi import Query
from backend.app.schemas.employee import (
    DepartmentSummary,
    EmployeeDirectoryQuery,
    EmployeeDirectoryResponse,
)
router = APIRouter(
    prefix="/employees",
    tags=["Employees"],
)


@router.get(
    "/me",
    response_model=EmployeeProfileResponse,
)
def get_my_profile(
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    try:

        profile = EmployeeService.get_my_profile(
            db=db,
            principal=current_user,
        )

    except EmployeeNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return profile
@router.get(
    "",
    response_model=EmployeeDirectoryResponse,
)
def search_employees(
    filters: Annotated[
        EmployeeDirectoryQuery,
        Query(),
    ],
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    result = EmployeeService.search_employees(
        db=db,
        principal=current_user,
        filters=filters,
    )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/departments",
    response_model=list[DepartmentSummary],
)
def get_department_summary(
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    result = EmployeeService.get_department_summary(
        db=db,
        principal=current_user,
    )

    response.headers["Cache-Control"] = "no-store"

    return result

@router.get(
    "/{employee_id}",
    response_model=EmployeeProfileResponse,
)
def get_employee_profile(
    employee_id: Annotated[int, Path(gt=0)],
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):

    try:

        profile = EmployeeService.get_profile(
            db=db,
            principal=current_user,
            employee_id=employee_id,
        )

    except EmployeeNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return profile