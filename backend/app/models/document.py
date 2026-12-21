from __future__ import annotations

from datetime import date, datetime

from pgvector.sqlalchemy import VECTOR

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import TimestampMixin
from backend.app.models.role import Permission


EMBEDDING_DIMENSIONS = 768


class HRDocument(TimestampMixin, Base):

    __tablename__ = "hr_documents"

    __table_args__ = (
        UniqueConstraint(
            "policy_code",
            "version_number",
            name="uq_document_policy_version"
        ),

        CheckConstraint(
            "version_number > 0",
            name="valid_version"
        ),

        CheckConstraint(
            "status IN ('draft', 'published', 'retired')",
            name="valid_status"
        ),

        CheckConstraint(
            "content_sha256 ~ '^[0-9a-f]{64}$'",
            name="valid_content_hash"
        ),

        CheckConstraint(
            "status <> 'published' OR published_at IS NOT NULL",
            name="valid_publish_date"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    policy_code: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    version_number: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False
    )

    source_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    source_locator: Mapped[str | None] = mapped_column(
        String(500)
    )

    content_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    required_permission_id: Mapped[int] = mapped_column(
        ForeignKey("permissions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    effective_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        server_default="draft",
        index=True,
        nullable=False
    )

    required_permission: Mapped[Permission] = relationship(
        "Permission"
    )

    embeddings: Mapped[list[DocumentEmbedding]] = relationship(
        "DocumentEmbedding",
        back_populates="document"
    )


class DocumentEmbedding(TimestampMixin, Base):

    __tablename__ = "document_embeddings"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "chunk_index",
            "embedding_model",
            name="uq_document_chunk_model"
        ),

        CheckConstraint(
            "chunk_index >= 0",
            name="valid_chunk_index"
        ),

        CheckConstraint(
            "page_number IS NULL OR page_number > 0",
            name="valid_page_number"
        ),

        CheckConstraint(
            "length(trim(content)) > 0",
            name="non_empty_content"
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    document_id: Mapped[int] = mapped_column(
        ForeignKey("hr_documents.id", ondelete="RESTRICT"),
        nullable=False
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    page_number: Mapped[int | None] = mapped_column(Integer)

    section_title: Mapped[str | None] = mapped_column(
        String(255)
    )

    embedding_model: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False
    )

    embedding: Mapped[list[float]] = mapped_column(
        VECTOR(EMBEDDING_DIMENSIONS),
        nullable=False
    )

    document: Mapped[HRDocument] = relationship(
        "HRDocument",
        back_populates="embeddings"
    )