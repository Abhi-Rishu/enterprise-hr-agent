import hashlib
import secrets

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.auth_session import (
    auth_sessions,
    refresh_tokens,
)
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
    load_authenticated_user,
)


def utc_now() -> datetime:

    return datetime.now(timezone.utc)


def refresh_digest(token: str) -> str:

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class SessionCredentials:

    session_id: UUID
    user_id: int
    expires_at: datetime

    refresh_token: str = field(
        repr=False
    )


class SessionService:

    @staticmethod
    def create_session(
        db: Session,
        principal: AuthenticatedPrincipal,
    ) -> SessionCredentials:

        session_id = uuid4()
        now = utc_now()

        expires_at = now + timedelta(
            days=settings.jwt_refresh_token_days
        )

        refresh_token = secrets.token_urlsafe(48)

        db.execute(
            auth_sessions.insert().values(
                id=session_id,
                user_id=principal.user_id,
                created_at=now,
                expires_at=expires_at,
                revoked_at=None,
            )
        )

        db.execute(
            refresh_tokens.insert().values(
                token_digest=refresh_digest(
                    refresh_token
                ),
                session_id=session_id,
                issued_at=now,
                used_at=None,
            )
        )

        return SessionCredentials(
            session_id=session_id,
            user_id=principal.user_id,
            expires_at=expires_at,
            refresh_token=refresh_token,
        )

    @staticmethod
    def is_session_active(
        db: Session,
        user_id: int,
        session_id: UUID,
    ) -> bool:

        statement = select(
            auth_sessions.c.id
        ).where(
            auth_sessions.c.id == session_id,
            auth_sessions.c.user_id == user_id,
            auth_sessions.c.revoked_at.is_(None),
            auth_sessions.c.expires_at > utc_now(),
        )

        return db.scalar(statement) is not None

    @staticmethod
    def revoke_session(
        db: Session,
        user_id: int,
        session_id: UUID,
    ) -> None:

        statement = (
            update(auth_sessions)
            .where(
                auth_sessions.c.id == session_id,
                auth_sessions.c.user_id == user_id,
                auth_sessions.c.revoked_at.is_(None),
            )
            .values(
                revoked_at=utc_now()
            )
        )

        db.execute(statement)

    @staticmethod
    def rotate_refresh_token(
        db: Session,
        refresh_token: str,
    ) -> SessionCredentials | None:

        if (
            len(refresh_token) != 64
            or not refresh_token.isascii()
        ):
            return None

        token_digest = refresh_digest(
            refresh_token
        )

        session_id = db.scalar(
            select(
                refresh_tokens.c.session_id
            ).where(
                refresh_tokens.c.token_digest
                == token_digest
            )
        )

        if session_id is None:
            return None

        # Serialize refresh operations for this session.
        session = db.execute(
            select(auth_sessions)
            .where(
                auth_sessions.c.id == session_id
            )
            .with_for_update()
        ).mappings().one_or_none()

        now = utc_now()

        if session is None:
            return None

        if (
            session["revoked_at"] is not None
            or session["expires_at"] <= now
        ):
            return None

        # Re-read token state after acquiring the lock.
        token_record = db.execute(
            select(refresh_tokens).where(
                refresh_tokens.c.token_digest
                == token_digest
            )
        ).mappings().one_or_none()

        if token_record is None:
            return None

        # A consumed token was submitted again.
        if token_record["used_at"] is not None:

            SessionService.revoke_session(
                db=db,
                user_id=session["user_id"],
                session_id=session_id,
            )

            return None

        principal = load_authenticated_user(
            db,
            session["user_id"],
        )

        # Reject sessions belonging to disabled users.
        if principal is None:

            SessionService.revoke_session(
                db=db,
                user_id=session["user_id"],
                session_id=session_id,
            )

            return None

        # Consume the previous token.
        db.execute(
            update(refresh_tokens)
            .where(
                refresh_tokens.c.token_digest
                == token_digest
            )
            .values(
                used_at=now
            )
        )

        # Generate its replacement.
        new_refresh_token = secrets.token_urlsafe(48)

        db.execute(
            refresh_tokens.insert().values(
                token_digest=refresh_digest(
                    new_refresh_token
                ),
                session_id=session_id,
                issued_at=now,
                used_at=None,
            )
        )

        return SessionCredentials(
            session_id=session_id,
            user_id=session["user_id"],
            expires_at=session["expires_at"],
            refresh_token=new_refresh_token,
        )