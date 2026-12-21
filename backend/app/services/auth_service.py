import secrets
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.core.security import (
    hash_password,
    verify_password,
)
from backend.app.models import AuditLog, User
from backend.app.repositories.user_repository import (
    UserRepository,
)


_DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: int
    email: str
    role: str
    employee_id: int | None
    permissions: frozenset[str]


def to_principal(user: User) -> AuthenticatedPrincipal:

    return AuthenticatedPrincipal(
        user_id=user.id,
        email=user.email,
        role=user.role.name,
        employee_id=user.employee_id,
        permissions=frozenset(
            permission.code
            for permission in user.role.permissions
        ),
    )


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> AuthenticatedPrincipal | None:

    user = UserRepository.get_by_email(db, email)

    if user is None or not user.is_active:
        verify_password(password, _DUMMY_HASH)
        return None

    if not verify_password(password, user.password_hash):
        return None

    return to_principal(user)


def load_authenticated_user(
    db: Session,
    user_id: int,
) -> AuthenticatedPrincipal | None:

    user = UserRepository.get_by_id(db, user_id)

    if user is None or not user.is_active:
        return None

    return to_principal(user)


def record_login(
    db: Session,
    principal: AuthenticatedPrincipal | None,
) -> None:

    statement = (
        AuditLog.__table__
        .insert()
        .inline()
        .values(
            actor_user_id=(
                principal.user_id if principal else None
            ),
            action="auth.login",
            resource_type="user",
            resource_id=(
                str(principal.user_id) if principal else None
            ),
            outcome="success" if principal else "denied",
            details={},
        )
    )

    db.execute(statement)