from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.db.session import SessionLocal
from backend.app.main import app
from backend.app.models import Role, User
from backend.app.services.auth_service import (
    load_authenticated_user,
)


@pytest.fixture
def session_api_context(
    monkeypatch,
    committed_session_factory,
):

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr("session-test-secret-" + "x" * 48),
    )

    with SessionLocal() as db:

        user_id = db.scalar(
            select(User.id)
            .join(
                Role,
                User.role_id == Role.id,
            )
            .where(
                Role.name == "employee",
                User.is_active.is_(True),
            )
            .limit(1)
        )

        assert user_id is not None

        principal = load_authenticated_user(
            db,
            user_id,
        )

        assert principal is not None

    credentials = committed_session_factory(
        principal
    )

    access_token = create_access_token(
        user_id,
        credentials.session_id,
    )

    return {
        "principal": principal,
        "credentials": credentials,
        "access_token": access_token,
    }


def bearer_headers(token):

    return {
        "Authorization": f"Bearer {token}"
    }


def refresh_request(client, token):

    return client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": token
        },
    )


def test_valid_session_access_token(
    session_api_context,
):

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(
                session_api_context["access_token"]
            ),
        )

    assert response.status_code == 200


def test_legacy_token_without_session_rejected(
    session_api_context,
):

    principal = session_api_context["principal"]

    token = create_access_token(
        principal.user_id
    )

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(token),
        )

    assert response.status_code == 401


def test_session_user_mismatch_rejected(
    session_api_context,
):

    credentials = session_api_context["credentials"]

    invalid_token = create_access_token(
        credentials.user_id + 1000000,
        credentials.session_id,
    )

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(invalid_token),
        )

    assert response.status_code == 401


def test_unknown_refresh_token():

    with TestClient(app) as client:

        response = refresh_request(
            client,
            "x" * 64,
        )

    assert response.status_code == 401


def test_refresh_endpoint_rotates_credentials(
    session_api_context,
):

    original = session_api_context["credentials"]

    with TestClient(app) as client:

        response = refresh_request(
            client,
            original.refresh_token,
        )

        assert response.status_code == 200

        result = response.json()

        assert result["refresh_token"] != (
            original.refresh_token
        )

        assert result["access_token"] != (
            session_api_context["access_token"]
        )

        assert result["session_id"] == str(
            original.session_id
        )

        protected = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(
                result["access_token"]
            ),
        )

        assert protected.status_code == 200


def test_refresh_replay_invalidates_access(
    session_api_context,
):

    original = session_api_context["credentials"]

    with TestClient(app) as client:

        first = refresh_request(
            client,
            original.refresh_token,
        )

        assert first.status_code == 200

        rotated = first.json()

        replay = refresh_request(
            client,
            original.refresh_token,
        )

        assert replay.status_code == 401

        protected = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(
                rotated["access_token"]
            ),
        )

        assert protected.status_code == 401

        refresh = refresh_request(
            client,
            rotated["refresh_token"],
        )

        assert refresh.status_code == 401


def test_logout_revokes_session(
    session_api_context,
):

    token = session_api_context["access_token"]
    credentials = session_api_context["credentials"]

    with TestClient(app) as client:

        response = client.post(
            "/api/v1/auth/logout",
            headers=bearer_headers(token),
        )

        assert response.status_code == 204

        protected = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(token),
        )

        assert protected.status_code == 401

        refreshed = refresh_request(
            client,
            credentials.refresh_token,
        )

        assert refreshed.status_code == 401


def test_logout_preserves_independent_session(
    session_api_context,
    committed_session_factory,
):

    principal = session_api_context["principal"]

    other = committed_session_factory(
        principal
    )

    other_token = create_access_token(
        principal.user_id,
        other.session_id,
    )

    with TestClient(app) as client:

        logout = client.post(
            "/api/v1/auth/logout",
            headers=bearer_headers(
                session_api_context["access_token"]
            ),
        )

        assert logout.status_code == 204

        response = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(other_token),
        )

        assert response.status_code == 200


def test_concurrent_refresh_replay(
    session_api_context,
):

    token = (
        session_api_context["credentials"]
        .refresh_token
    )

    barrier = Barrier(2)

    def attempt_refresh():

        with TestClient(app) as client:

            barrier.wait(timeout=10)

            return refresh_request(
                client,
                token,
            )

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        first = executor.submit(attempt_refresh)
        second = executor.submit(attempt_refresh)

        responses = [
            first.result(timeout=30),
            second.result(timeout=30),
        ]

    assert sorted(
        response.status_code
        for response in responses
    ) == [200, 401]

    successful = next(
        response.json()
        for response in responses
        if response.status_code == 200
    )

    # The second use triggers session revocation.
    with TestClient(app) as client:

        protected = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(
                successful["access_token"]
            ),
        )

    assert protected.status_code == 401


def test_expired_session_access_rejected(
    session_api_context,
    monkeypatch,
):

    credentials = session_api_context["credentials"]

    future = (
        credentials.expires_at
        + timedelta(seconds=1)
    )

    monkeypatch.setattr(
        "backend.app.services.session_service.utc_now",
        lambda: future,
    )

    with TestClient(app) as client:

        response = client.get(
            "/api/v1/auth/me",
            headers=bearer_headers(
                session_api_context["access_token"]
            ),
        )

    assert response.status_code == 401