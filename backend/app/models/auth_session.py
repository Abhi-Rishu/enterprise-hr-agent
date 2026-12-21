from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    Uuid,
)

from backend.app.models import User


metadata = User.__table__.metadata


auth_sessions = Table(
    "auth_sessions",
    metadata,

    Column(
        "id",
        Uuid(as_uuid=True),
        primary_key=True,
    ),

    Column(
        "user_id",
        ForeignKey(
            User.__table__.c.id,
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    ),

    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
    ),

    Column(
        "expires_at",
        DateTime(timezone=True),
        nullable=False,
    ),

    Column(
        "revoked_at",
        DateTime(timezone=True),
        nullable=True,
    ),

    CheckConstraint(
        "expires_at > created_at",
        name="ck_auth_sessions_valid_expiry",
    ),
)


refresh_tokens = Table(
    "refresh_tokens",
    metadata,

    Column(
        "token_digest",
        String(64),
        primary_key=True,
    ),

    Column(
        "session_id",
        Uuid(as_uuid=True),
        ForeignKey(
            "auth_sessions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    ),

    Column(
        "issued_at",
        DateTime(timezone=True),
        nullable=False,
    ),

    Column(
        "used_at",
        DateTime(timezone=True),
        nullable=True,
    ),
)


Index(
    "uq_refresh_tokens_active_session",
    refresh_tokens.c.session_id,
    unique=True,
    postgresql_where=(
        refresh_tokens.c.used_at.is_(None)
    ),
)