from unittest.mock import Mock

import pytest

from scripts.generate_hr_policies import (
    generate_policy_files,
)

from backend.app.services.policy_loader import (
    prepare_policy_documents,
)

from backend.app.services.embedding_service import (
    EmbeddingServiceError,
)

from backend.app.services.policy_ingestion_service import (
    PolicyIngestionError,
    PolicyIngestionService,
)


@pytest.fixture
def documents(tmp_path):

    generate_policy_files(tmp_path)

    return prepare_policy_documents(
        tmp_path
    )


@pytest.fixture
def embeddings():

    service = Mock()

    service.model_key = (
        "gemini-embedding-2:768:qa-v1"
    )

    def embed(inputs):

        return [

            [1.0] * 768

            for _ in inputs
        ]

    service.embed_documents.side_effect = embed

    return service


def test_empty_document_list():

    with pytest.raises(
        PolicyIngestionError,
        match="No policy documents",
    ):

        PolicyIngestionService.validate_documents(
            []
        )


def test_duplicate_document_version(
    documents,
):

    with pytest.raises(
        PolicyIngestionError,
        match="Duplicate policy version",
    ):

        PolicyIngestionService.validate_documents(
            [
                documents[0],
                documents[0],
            ]
        )


def test_invalid_chunk_sequence(
    documents,
):

    policy = documents[0]

    invalid_chunk = (
        policy.chunks[0].model_copy(
            update={
                "chunk_index": 5,
            }
        )
    )

    invalid_policy = policy.model_copy(
        update={
            "chunks": (invalid_chunk,),
        }
    )

    with pytest.raises(
        PolicyIngestionError,
        match="Invalid policy chunk sequence",
    ):

        PolicyIngestionService.validate_documents(
            [invalid_policy]
        )


def test_generate_all_vectors(
    documents,
    embeddings,
):

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    vectors = service.generate_vectors(
        documents
    )

    assert len(vectors) == 50

    assert all(
        len(vector) == 768
        for vector in vectors
    )

    embeddings.embed_documents.assert_called_once()


def test_embedding_count_mismatch(
    documents,
    embeddings,
):

    embeddings.embed_documents.side_effect = None

    embeddings.embed_documents.return_value = []

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    with pytest.raises(
        PolicyIngestionError,
        match="Unexpected number",
    ):

        service.generate_vectors(
            documents
        )


def test_invalid_embedding_dimensions(
    documents,
    embeddings,
):

    embeddings.embed_documents.side_effect = (

        lambda inputs: [

            [1.0] * 767

            for _ in inputs
        ]
    )

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    with pytest.raises(
        EmbeddingServiceError,
        match="Invalid embedding dimensions",
    ):

        service.generate_vectors(
            documents
        )


def test_no_pending_documents(
    embeddings,
):

    service = PolicyIngestionService(
        embeddings=embeddings
    )

    assert service.generate_vectors([]) == []

    embeddings.embed_documents.assert_not_called()