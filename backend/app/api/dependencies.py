from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from backend.app.core.authorization import (
    ensure_permissions,
)
from backend.app.core.security import (
    InvalidAccessToken,
    decode_session_access_token,
)
from backend.app.db.session import get_db
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
    load_authenticated_user,
)
from backend.app.services.session_service import (
    SessionService,
)


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedSession:

    principal: AuthenticatedPrincipal
    session_id: UUID


def unauthorized() -> HTTPException:

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials.",
        headers={
            "WWW-Authenticate": "Bearer",
            "Cache-Control": "no-store",
        },
    )


def get_authenticated_session(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedSession:

    if credentials is None:
        raise unauthorized()

    if credentials.scheme.lower() != "bearer":
        raise unauthorized()

    try:

        user_id, session_id = (
            decode_session_access_token(
                credentials.credentials
            )
        )

    except InvalidAccessToken:
        raise unauthorized() from None

    if not SessionService.is_session_active(
        db=db,
        user_id=user_id,
        session_id=session_id,
    ):
        raise unauthorized()

    principal = load_authenticated_user(
        db,
        user_id,
    )

    if principal is None:
        raise unauthorized()

    return AuthenticatedSession(
        principal=principal,
        session_id=session_id,
    )


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedPrincipal:

    authenticated_session = (
        get_authenticated_session(
            credentials=credentials,
            db=db,
        )
    )

    return authenticated_session.principal


def require_permissions(*permissions: str):

    def permission_dependency(
        current_user: Annotated[
            AuthenticatedPrincipal,
            Depends(get_current_user),
        ],
    ) -> AuthenticatedPrincipal:

        ensure_permissions(
            current_user,
            *permissions,
        )

        return current_user

    return permission_dependency