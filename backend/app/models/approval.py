from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Uuid
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.user import User
from backend.app.models.leave import LeaveRequest


class ApprovalRequest(TimestampMixin, Base):

    __tablename__ = "approval_requests"

    __table_args__ = (
        ForeignKeyConstraint(
            ["thread_id", "requested_by_id"],
            [
                "conversation_threads.id",
                "conversation_threads.user_id"
            ],
            ondelete="RESTRICT"
        ),

        CheckConstraint(
            "status IN ('pending', 'approved', "
            "'rejected', 'cancelled', 'expired')",
            name="valid_status"
        ),

        CheckConstraint(
            "reviewer_id IS NULL OR "
            "reviewer_id <> requested_by_id",
            name="prevent_self_approval"
        ),

        CheckConstraint(
            "status NOT IN ('approved', 'rejected') OR "
            "(reviewer_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="valid_review"
        ),

        CheckConstraint(
            "status <> 'pending' OR "
            "(reviewer_id IS NULL AND decided_at IS NULL)",
            name="valid_pending_approval"
        )
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4
    )

    leave_request_id: Mapped[int] = mapped_column(
        ForeignKey("leave_requests.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False
    )

    requested_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False
    )

    thread_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        index=True
    )

    idempotency_key: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        unique=True,
        nullable=False
    )

    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
        nullable=False
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    decision_note: Mapped[str | None] = mapped_column(
        String(500)
    )

    leave_request: Mapped[LeaveRequest] = relationship(
        "LeaveRequest"
    )

    requester: Mapped[User] = relationship(
        "User",
        foreign_keys=[requested_by_id]
    )

    reviewer: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[reviewer_id]
    )