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
from backend.app.schemas.attendance import (
    AttendancePeriod,
    AttendanceSummary,
    DepartmentAttendanceSummary,
    EmployeeAttendanceReport,
)
from backend.app.services.attendance_service import (
    AttendanceService,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)
from backend.app.services.employee_service import (
    EmployeeNotFound,
)


router = APIRouter(
    prefix="/attendance",
    tags=["Attendance"],
)


@router.get(
    "/me",
    response_model=EmployeeAttendanceReport,
)
def get_my_attendance(
    period: Annotated[
        AttendancePeriod,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    try:

        result = AttendanceService.get_my_report(
            db,
            principal,
            period,
        )

    except EmployeeNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/employees/{employee_id}",
    response_model=EmployeeAttendanceReport,
)
def get_employee_attendance(
    employee_id: Annotated[int, Path(gt=0)],
    period: Annotated[
        AttendancePeriod,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    try:

        result = AttendanceService.get_employee_report(
            db,
            principal,
            employee_id,
            period,
        )

    except EmployeeNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/summary",
    response_model=AttendanceSummary,
)
def get_organization_summary(
    period: Annotated[
        AttendancePeriod,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    result = AttendanceService.get_organization_summary(
        db,
        principal,
        period,
    )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/departments",
    response_model=list[DepartmentAttendanceSummary],
)
def get_department_summaries(
    period: Annotated[
        AttendancePeriod,
        Query(),
    ],
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    result = AttendanceService.get_department_summaries(
        db,
        principal,
        period,
    )

    response.headers["Cache-Control"] = "no-store"

    return result