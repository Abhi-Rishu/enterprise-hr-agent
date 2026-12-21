from typing import Annotated
from backend.app.core.authorization import ensure_permissions

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from backend.app.core.security import (
    InvalidAccessToken,
    decode_access_token,
)
from backend.app.db.session import get_db
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
    load_authenticated_user,
)


bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials.",
        headers={
            "WWW-Authenticate": "Bearer",
            "Cache-Control": "no-store",
        },
    )


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedPrincipal:

    if credentials is None:
        raise unauthorized()

    if credentials.scheme.lower() != "bearer":
        raise unauthorized()

    try:
        user_id = decode_access_token(
            credentials.credentials
        )

    except InvalidAccessToken:
        raise unauthorized() from None

    principal = load_authenticated_user(db, user_id)

    if principal is None:
        raise unauthorized()

    return principal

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