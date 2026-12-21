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