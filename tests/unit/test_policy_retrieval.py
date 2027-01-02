from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pydantic import ValidationError

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.schemas.policy import (
    PolicySearchQuery,
)

from backend.app.services.embedding_service import (
    EmbeddingServiceError,
)

from backend.app.services.policy_retrieval_service import (
    PolicyRetrievalService,
    PolicyRepository,
)

from scripts.seed_config import (
    ROLE_PERMISSIONS,
)


@pytest.fixture
def embeddings():

    service = Mock()

    service.model_key = (
        "gemini-embedding-2:768:qa-v1"
    )

    service.embed_query.return_value = (
        [1.0] + [0.0] * 767
    )

    return service


@pytest.mark.parametrize(
    "role,expected",
    [
        (
            "employee",
            frozenset({
                "policy:read:general",
            }),
        ),
        (
            "hr_manager",
            frozenset({
                "policy:read:general",
                "policy:read:restricted",
            }),
        ),
        (
            "admin",
            frozenset({
                "policy:read:general",
            }),
        ),
    ],
)
def test_role_permission_filtering(
    monkeypatch,
    embeddings,
    role,
    expected,
):

    repository = Mock(
        return_value=[]
    )

    monkeypatch.setattr(
        PolicyRepository,
        "search",
        repository,
    )

    principal = SimpleNamespace(
        permissions=frozenset(
            ROLE_PERMISSIONS[role]
        )
    )

    service = PolicyRetrievalService(
        embeddings=embeddings
    )

    db = Mock()

    result = service.search(
        db=db,

        principal=principal,

        filters=PolicySearchQuery(
            query="What is the company policy?"
        ),
    )

    assert result.match_count == 0

    arguments = (
        repository.call_args.kwargs
    )

    assert arguments["db"] is db

    assert (
        arguments["allowed_permissions"]
        == expected
    )

    assert (
        arguments["embedding_model"]
        == embeddings.model_key
    )

    assert arguments["top_k"] == 5

    embeddings.embed_query.assert_called_once()


def test_permission_denied_before_embedding(
    monkeypatch,
    embeddings,
):

    repository = Mock()

    monkeypatch.setattr(
        PolicyRepository,
        "search",
        repository,
    )

    principal = SimpleNamespace(
        permissions=frozenset()
    )

    service = PolicyRetrievalService(
        embeddings=embeddings
    )

    with pytest.raises(
        AuthorizationDenied
    ):

        service.search(
            db=Mock(),

            principal=principal,

            filters=PolicySearchQuery(
                query="Show HR policies."
            ),
        )

    embeddings.embed_query.assert_not_called()

    repository.assert_not_called()


def test_empty_search_response(
    monkeypatch,
    embeddings,
):

    monkeypatch.setattr(
        PolicyRepository,
        "search",
        Mock(return_value=[]),
    )

    principal = SimpleNamespace(
        permissions=frozenset({
            "policy:read:general",
        })
    )

    service = PolicyRetrievalService(
        embeddings=embeddings
    )

    response = service.search(
        db=Mock(),

        principal=principal,

        filters=PolicySearchQuery(
            query="Unrelated question"
        ),
    )

    assert response.matches == []

    assert response.match_count == 0


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "   "},

        {"query": "x" * 4001},

        {"query": "Policy", "top_k": 11},
    ],
)
def test_invalid_search_parameters(
    payload,
):

    with pytest.raises(ValidationError):

        PolicySearchQuery(
            **payload
        )


def test_embedding_failure_propagates(
    monkeypatch,
    embeddings,
):

    embeddings.embed_query.side_effect = (
        EmbeddingServiceError(
            "Synthetic embedding failure."
        )
    )

    repository = Mock()

    monkeypatch.setattr(
        PolicyRepository,
        "search",
        repository,
    )

    service = PolicyRetrievalService(
        embeddings=embeddings
    )

    principal = SimpleNamespace(
        permissions=frozenset({
            "policy:read:general",
        })
    )

    with pytest.raises(
        EmbeddingServiceError
    ):

        service.search(
            db=Mock(),

            principal=principal,

            filters=PolicySearchQuery(
                query="What is the leave policy?"
            ),
        )

    repository.assert_not_called()