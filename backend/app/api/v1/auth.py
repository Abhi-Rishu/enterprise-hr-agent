from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_current_user,
    unauthorized,
)
from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.db.session import get_db
from backend.app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
    authenticate_user,
    record_login,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def principal_response(
    principal: AuthenticatedPrincipal,
) -> CurrentUserResponse:

    return CurrentUserResponse(
        user_id=principal.user_id,
        email=principal.email,
        role=principal.role,
        employee_id=principal.employee_id,
        permissions=sorted(principal.permissions),
    )


@router.post("/login", response_model=LoginResponse)
def login(
    data: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> LoginResponse:

    principal = authenticate_user(
        db=db,
        email=data.email,
        password=data.password.get_secret_value(),
    )

    if principal is None:

        record_login(db, None)
        db.commit()

        raise unauthorized()

    access_token = create_access_token(
        principal.user_id
    )

    record_login(db, principal)
    db.commit()

    response.headers["Cache-Control"] = "no-store"

    return LoginResponse(
        access_token=access_token,
        expires_in=settings.jwt_access_token_minutes * 60,
        user=principal_response(principal),
    )


@router.get("/me", response_model=CurrentUserResponse)
def me(
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
) -> CurrentUserResponse:

    response.headers["Cache-Control"] = "no-store"

    return principal_response(current_user)