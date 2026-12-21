from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.user import User


class ConversationThread(TimestampMixin, Base):

    __tablename__ = "conversation_threads"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "user_id",
            name="uq_thread_id_owner"
        ),

        CheckConstraint(
            "status IN ('active', 'archived')",
            name="valid_status"
        )
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False
    )

    title: Mapped[str | None] = mapped_column(
        String(255)
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        server_default="active",
        nullable=False
    )

    user: Mapped[User] = relationship("User")