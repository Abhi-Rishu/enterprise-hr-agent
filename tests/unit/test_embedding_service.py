import math

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from pydantic import SecretStr

import backend.app.services.embedding_service as module

from backend.app.models.document import (
    EMBEDDING_DIMENSIONS,
)

from backend.app.services.embedding_service import (
    EmbeddingService,
    EmbeddingServiceError,
)


@pytest.fixture
def service():

    return EmbeddingService()


@pytest.fixture
def mock_client(monkeypatch):

    monkeypatch.setattr(
        module.settings,
        "google_api_key",
        SecretStr("synthetic-test-key"),
    )

    monkeypatch.setattr(
        module.settings,
        "embedding_model",
        "gemini-embedding-2",
    )

    monkeypatch.setattr(
        module.settings,
        "embedding_batch_size",
        16,
    )

    client = MagicMock()

    client.__enter__.return_value = client

    def generate_embeddings(**kwargs):

        contents = kwargs["contents"]

        return SimpleNamespace(
            embeddings=[
                SimpleNamespace(
                    values=[
                        3.0
                    ] * EMBEDDING_DIMENSIONS
                )
                for _ in contents
            ]
        )

    client.models.embed_content.side_effect = (
        generate_embeddings
    )

    constructor = MagicMock(
        return_value=client
    )

    monkeypatch.setattr(
        module.genai,
        "Client",
        constructor,
    )

    return client


def test_document_embedding(
    service,
    mock_client,
):

    vector = service.embed_document(
        title="Work From Home Policy",
        content="Employees may work remotely.",
    )

    assert len(vector) == EMBEDDING_DIMENSIONS

    assert math.isclose(
        math.hypot(*vector),
        1.0,
        rel_tol=1e-6,
    )

    arguments = (
        mock_client.models.embed_content
        .call_args.kwargs
    )

    assert arguments["model"] == "gemini-embedding-2"

    assert (
        arguments["config"].output_dimensionality
        == 768
    )

    assert (
        arguments["contents"][0].parts[0].text
        == (
            "title: Work From Home Policy | "
            "text: Employees may work remotely."
        )
    )


def test_query_embedding(
    service,
    mock_client,
):

    vector = service.embed_query(
        "Can I work from home?"
    )

    assert len(vector) == 768

    arguments = (
        mock_client.models.embed_content
        .call_args.kwargs
    )

    assert (
        arguments["contents"][0].parts[0].text
        == (
            "task: question answering | "
            "query: Can I work from home?"
        )
    )


def test_document_batching(
    service,
    mock_client,
):

    documents = [
        (
            f"Policy {index}",
            f"Synthetic content {index}",
        )
        for index in range(17)
    ]

    vectors = service.embed_documents(
        documents
    )

    assert len(vectors) == 17

    assert all(
        len(vector) == 768
        for vector in vectors
    )

    assert (
        mock_client.models.embed_content.call_count
        == 2
    )

    calls = (
        mock_client.models.embed_content
        .call_args_list
    )

    assert len(
        calls[0].kwargs["contents"]
    ) == 16

    assert len(
        calls[1].kwargs["contents"]
    ) == 1


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "x" * 4001,
    ],
)
def test_invalid_embedding_input(
    service,
    mock_client,
    text,
):

    with pytest.raises(ValueError):

        service.embed_query(text)

    mock_client.models.embed_content.assert_not_called()


@pytest.mark.parametrize(
    "values",
    [
        None,
        [1.0] * 767,
        [0.0] * 768,
        [float("nan")] * 768,
    ],
)
def test_invalid_vectors(
    service,
    values,
):

    with pytest.raises(
        EmbeddingServiceError
    ):

        service.normalize_vector(values)


def test_missing_api_key(
    service,
    monkeypatch,
):

    monkeypatch.setattr(
        module.settings,
        "google_api_key",
        None,
    )

    with pytest.raises(
        EmbeddingServiceError,
        match="Google API key is not configured",
    ):

        service.embed_query(
            "What is the leave policy?"
        )


def test_invalid_response_count(
    service,
    mock_client,
):

    mock_client.models.embed_content.side_effect = None

    mock_client.models.embed_content.return_value = (
        SimpleNamespace(
            embeddings=[]
        )
    )

    with pytest.raises(
        EmbeddingServiceError,
        match="Unexpected embedding response count",
    ):

        service.embed_query(
            "What is the leave policy?"
        )


def test_provider_error_is_sanitized(
    service,
    mock_client,
):

    mock_client.models.embed_content.side_effect = (
        RuntimeError(
            "Sensitive provider error details"
        )
    )

    with pytest.raises(
        EmbeddingServiceError
    ) as captured:

        service.embed_query(
            "What is the leave policy?"
        )

    assert str(captured.value) == (
        "Unable to generate text embeddings."
    )

    assert (
        "Sensitive provider error details"
        not in str(captured.value)
    )


def test_empty_document_batch(
    service,
    mock_client,
):

    vectors = service.embed_documents([])

    assert vectors == []

    mock_client.models.embed_content.assert_not_called()