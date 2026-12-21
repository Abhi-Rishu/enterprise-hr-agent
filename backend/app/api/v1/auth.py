from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Response,
    status,
)
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    AuthenticatedSession,
    get_authenticated_session,
    get_current_user,
    unauthorized,
)
from backend.app.core.config import settings
from backend.app.core.security import (
    create_access_token,
)
from backend.app.db.session import get_db
from backend.app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    RefreshRequest,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
    authenticate_user,
    load_authenticated_user,
    record_login,
)
from backend.app.services.session_service import (
    SessionCredentials,
    SessionService,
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
        permissions=sorted(
            principal.permissions
        ),
    )


def build_login_response(
    principal: AuthenticatedPrincipal,
    credentials: SessionCredentials,
) -> LoginResponse:

    access_token = create_access_token(
        user_id=principal.user_id,
        session_id=credentials.session_id,
    )

    return LoginResponse(
        access_token=access_token,
        refresh_token=credentials.refresh_token,
        expires_in=(
            settings.jwt_access_token_minutes * 60
        ),
        refresh_expires_at=credentials.expires_at,
        session_id=credentials.session_id,
        user=principal_response(principal),
    )


@router.post(
    "/login",
    response_model=LoginResponse,
)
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

    credentials = SessionService.create_session(
        db=db,
        principal=principal,
    )

    result = build_login_response(
        principal,
        credentials,
    )

    record_login(db, principal)

    db.commit()

    response.headers["Cache-Control"] = "no-store"

    return result


@router.post(
    "/refresh",
    response_model=LoginResponse,
)
def refresh(
    data: RefreshRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> LoginResponse:

    credentials = (
        SessionService.rotate_refresh_token(
            db=db,
            refresh_token=(
                data.refresh_token.get_secret_value()
            ),
        )
    )

    if credentials is None:

        # Persist revocation if token replay
        # was detected before returning 401.
        db.commit()

        raise unauthorized()

    principal = load_authenticated_user(
        db,
        credentials.user_id,
    )

    if principal is None:

        SessionService.revoke_session(
            db=db,
            user_id=credentials.user_id,
            session_id=credentials.session_id,
        )

        db.commit()

        raise unauthorized()

    result = build_login_response(
        principal,
        credentials,
    )

    db.commit()

    response.headers["Cache-Control"] = "no-store"

    return result


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def logout(
    authenticated_session: Annotated[
        AuthenticatedSession,
        Depends(get_authenticated_session),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Response:

    SessionService.revoke_session(
        db=db,
        user_id=(
            authenticated_session.principal.user_id
        ),
        session_id=(
            authenticated_session.session_id
        ),
    )

    db.commit()

    return Response(
        status_code=204,
        headers={
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def me(
    response: Response,
    current_user: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
) -> CurrentUserResponse:

    response.headers["Cache-Control"] = "no-store"

    return principal_response(current_user)