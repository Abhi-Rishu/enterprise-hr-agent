from uuid import uuid4
from unittest.mock import Mock

import pytest

from sqlalchemy import (
    create_engine,
    func,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.migration_config import (
    get_migration_url,
)

from backend.app.models.document import (
    HRDocument,
    DocumentEmbedding,
)

from backend.app.repositories.policy_repository import (
    PolicyRepository,
)

from backend.app.services.embedding_service import (
    EmbeddingServiceError,
)

from backend.app.services.policy_ingestion_service import (
    PolicyIngestionError,
    PolicyIngestionService,
)

from backend.app.services.policy_loader import (
    prepare_policy_documents,
)

from scripts.generate_hr_policies import (
    generate_policy_files,
)

from scripts.ingest_hr_policies import (
    guard_local_database,
)


@pytest.fixture
def policy_db():

    url = get_migration_url()

    guard_local_database(url)

    engine = create_engine(
        url,
        poolclass=NullPool,
    )

    try:

        with engine.connect() as connection:

            transaction = connection.begin()

            try:

                with Session(
                    bind=connection,

                    join_transaction_mode=(
                        "create_savepoint"
                    ),
                ) as session:

                    yield session

            finally:

                if transaction.is_active:

                    transaction.rollback()

    finally:

        engine.dispose()


@pytest.fixture
def policy(tmp_path):

    generate_policy_files(tmp_path)

    original = prepare_policy_documents(
        tmp_path
    )[0]

    unique_code = (
        "TEST-POLICY-"
        f"{uuid4().hex.upper()}"
    )

    metadata = original.metadata.model_copy(
        update={
            "policy_code": unique_code,

            "source_name": (
                unique_code.lower() + ".md"
            ),
        }
    )

    return original.model_copy(
        update={
            "metadata": metadata,
        }
    )


@pytest.fixture
def embeddings():

    service = Mock()

    service.model_key = (
        "gemini-embedding-2:768:qa-v1"
    )

    service.embed_documents.side_effect = (

        lambda inputs: [

            [1.0] * 768

            for _ in inputs
        ]
    )

    return service


def test_insert_and_repeat_ingestion(
    policy_db,
    policy,
    embeddings,
):

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    first = service.ingest(
        db=policy_db,
        documents=[policy],
    )

    assert first.documents_inserted == 1

    assert (
        first.chunks_inserted
        == len(policy.chunks)
    )

    second = service.ingest(
        db=policy_db,
        documents=[policy],
    )

    assert second.documents_inserted == 0

    assert second.documents_skipped == 1

    assert (
        second.chunks_skipped
        == len(policy.chunks)
    )

    embeddings.embed_documents.assert_called_once()

    document = policy_db.scalar(
        select(HRDocument)
        .where(
            HRDocument.policy_code
            == policy.metadata.policy_code
        )
    )

    assert document is not None

    assert document.status == "published"

    assert document.published_at is not None

    count = policy_db.scalar(
        select(
            func.count(DocumentEmbedding.id)
        )
        .where(
            DocumentEmbedding.document_id
            == document.id
        )
    )

    assert count == len(policy.chunks)


def test_conflicting_policy_version(
    policy_db,
    policy,
    embeddings,
):

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    service.ingest(
        db=policy_db,
        documents=[policy],
    )

    metadata = policy.metadata.model_copy(
        update={
            "content_sha256": "a" * 64,
        }
    )

    modified = policy.model_copy(
        update={
            "metadata": metadata,
        }
    )

    with pytest.raises(
        PolicyIngestionError,
        match="conflicts",
    ):

        service.ingest(
            db=policy_db,
            documents=[modified],
        )

    embeddings.embed_documents.assert_called_once()


def test_embedding_failure_leaves_no_document(
    policy_db,
    policy,
    embeddings,
):

    embeddings.embed_documents.side_effect = (
        EmbeddingServiceError(
            "Synthetic provider failure."
        )
    )

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    with pytest.raises(
        EmbeddingServiceError
    ):

        service.ingest(
            db=policy_db,
            documents=[policy],
        )

    document = policy_db.scalar(
        select(HRDocument)
        .where(
            HRDocument.policy_code
            == policy.metadata.policy_code
        )
    )

    assert document is None


def test_storage_failure_rolls_back_document(
    monkeypatch,
    policy_db,
    policy,
    embeddings,
):

    def fail_storage(*args, **kwargs):

        raise RuntimeError(
            "Synthetic storage failure."
        )

    monkeypatch.setattr(
        PolicyRepository,
        "insert_embeddings",
        fail_storage,
    )

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    with pytest.raises(
        RuntimeError,
        match="Synthetic storage failure",
    ):

        service.ingest(
            db=policy_db,
            documents=[policy],
        )

    document = policy_db.scalar(
        select(HRDocument)
        .where(
            HRDocument.policy_code
            == policy.metadata.policy_code
        )
    )

    assert document is None