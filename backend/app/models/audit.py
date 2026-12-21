from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
    text
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class AuditLog(Base):

    __tablename__ = "audit_logs"

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('success', 'denied', 'error')",
            name="valid_outcome"
        ),

        CheckConstraint(
            "jsonb_typeof(details) = 'object'",
            name="valid_details"
        ),

        Index(
            "ix_audit_logs_actor_created_at",
            "actor_user_id",
            "created_at"
        )
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True
    )

    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    action: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False
    )

    resource_type: Mapped[str | None] = mapped_column(
        String(50)
    )

    resource_id: Mapped[str | None] = mapped_column(
        String(100)
    )

    request_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        index=True
    )

    outcome: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    details: Mapped[dict[str, object]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False
    )