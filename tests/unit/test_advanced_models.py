from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateTable

from backend.app.db.base import Base

from backend.app.models import (
    HRDocument,
    DocumentEmbedding,
    ConversationThread,
    ApprovalRequest,
    AuditLog
)


ADVANCED_TABLES = {
    "hr_documents",
    "document_embeddings",
    "conversation_threads",
    "approval_requests",
    "audit_logs"
}


def test_advanced_models_registered():

    configure_mappers()

    assert ADVANCED_TABLES.issubset(Base.metadata.tables)


def test_embedding_dimensions():

    column = DocumentEmbedding.__table__.c.embedding

    assert column.type.dim == 768


def test_document_permission_required():

    column = HRDocument.__table__.c.required_permission_id

    assert column.nullable is False

    assert any(
        fk.target_fullname == "permissions.id"
        for fk in column.foreign_keys
    )


def test_conversation_owner_required():

    column = ConversationThread.__table__.c.user_id

    assert column.nullable is False

    assert any(
        fk.target_fullname == "users.id"
        for fk in column.foreign_keys
    )


def test_approval_security_constraints():

    table = ApprovalRequest.__table__

    assert table.c.idempotency_key.unique is True

    assert table.c.leave_request_id.unique is True

    assert any(
        set(constraint.column_keys)
        == {"thread_id", "requested_by_id"}

        for constraint in table.foreign_key_constraints
    )


def test_audit_log_structure():

    table = AuditLog.__table__

    assert "created_at" in table.columns
    assert "updated_at" not in table.columns

    assert table.c.actor_user_id.nullable is True


def test_vector_similarity_query():

    query_vector = [0.1] * 768

    statement = (
        select(DocumentEmbedding)
        .order_by(
            DocumentEmbedding.embedding.cosine_distance(
                query_vector
            )
        )
        .limit(3)
    )

    sql = str(
        statement.compile(
            dialect=postgresql.dialect()
        )
    )

    assert "<=>" in sql


def test_advanced_postgresql_ddl_compilation():

    for table_name in ADVANCED_TABLES:

        table = Base.metadata.tables[table_name]

        ddl = str(
            CreateTable(table).compile(
                dialect=postgresql.dialect()
            )
        )

        assert "CREATE TABLE" in ddl