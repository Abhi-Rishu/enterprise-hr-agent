from datetime import timedelta

import pytest
import os
from sqlalchemy import select

from backend.app.db.session import SessionLocal
from backend.app.models import Role, User
from backend.app.models.auth_session import (
    refresh_tokens,
)
from backend.app.services.auth_service import (
    load_authenticated_user,
)
from backend.app.services.session_service import (
    SessionService,
    refresh_digest,
)


@pytest.fixture
def session_context():

    with SessionLocal() as db:

        url = db.get_bind().url

        assert url.host in {
            "localhost",
            "127.0.0.1",
        }

        assert url.database == "workforceiq"

        test_db_mode = os.getenv(
            "WORKFORCEIQ_TEST_DB_MODE",
            "windows",
        )

        expected_ports = {
            "windows": 5433,
            "docker": 5432,
        }

        assert test_db_mode in expected_ports
        assert url.port == expected_ports[test_db_mode]

        try:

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

            credentials = (
                SessionService.create_session(
                    db,
                    principal,
                )
            )

            yield {
                "db": db,
                "principal": principal,
                "credentials": credentials,
            }

        finally:
            db.rollback()


def test_create_active_session(session_context):

    db = session_context["db"]
    credentials = session_context["credentials"]

    assert SessionService.is_session_active(
        db,
        credentials.user_id,
        credentials.session_id,
    )


def test_refresh_token_stored_as_digest(session_context):

    db = session_context["db"]
    credentials = session_context["credentials"]

    stored_digest = db.scalar(
        select(refresh_tokens.c.token_digest)
        .where(
            refresh_tokens.c.session_id
            == credentials.session_id
        )
    )

    assert stored_digest != credentials.refresh_token

    assert stored_digest == refresh_digest(
        credentials.refresh_token
    )


def test_refresh_token_rotation(session_context):

    db = session_context["db"]
    original = session_context["credentials"]

    rotated = SessionService.rotate_refresh_token(
        db,
        original.refresh_token,
    )

    assert rotated is not None

    assert rotated.session_id == original.session_id

    assert rotated.refresh_token != (
        original.refresh_token
    )

    assert rotated.expires_at == original.expires_at

    used_at = db.scalar(
        select(refresh_tokens.c.used_at)
        .where(
            refresh_tokens.c.token_digest
            == refresh_digest(original.refresh_token)
        )
    )

    assert used_at is not None


def test_refresh_token_replay_revokes_session(
    session_context,
):

    db = session_context["db"]
    original = session_context["credentials"]

    rotated = SessionService.rotate_refresh_token(
        db,
        original.refresh_token,
    )

    assert rotated is not None

    replay = SessionService.rotate_refresh_token(
        db,
        original.refresh_token,
    )

    assert replay is None

    assert not SessionService.is_session_active(
        db,
        original.user_id,
        original.session_id,
    )

    assert SessionService.rotate_refresh_token(
        db,
        rotated.refresh_token,
    ) is None


def test_unknown_refresh_token_rejected(
    session_context,
):

    result = SessionService.rotate_refresh_token(
        session_context["db"],
        "x" * 64,
    )

    assert result is None


def test_another_user_cannot_revoke_session(
    session_context,
):

    db = session_context["db"]
    credentials = session_context["credentials"]

    SessionService.revoke_session(
        db,
        credentials.user_id + 1000000,
        credentials.session_id,
    )

    assert SessionService.is_session_active(
        db,
        credentials.user_id,
        credentials.session_id,
    )


def test_revoked_session_cannot_refresh(
    session_context,
):

    db = session_context["db"]
    credentials = session_context["credentials"]

    for _ in range(2):

        SessionService.revoke_session(
            db,
            credentials.user_id,
            credentials.session_id,
        )

    assert not SessionService.is_session_active(
        db,
        credentials.user_id,
        credentials.session_id,
    )

    assert SessionService.rotate_refresh_token(
        db,
        credentials.refresh_token,
    ) is None


def test_expired_session_rejected(
    session_context,
    monkeypatch,
):

    db = session_context["db"]
    credentials = session_context["credentials"]

    future_time = (
        credentials.expires_at
        + timedelta(seconds=1)
    )

    monkeypatch.setattr(
        "backend.app.services.session_service.utc_now",
        lambda: future_time,
    )

    assert not SessionService.is_session_active(
        db,
        credentials.user_id,
        credentials.session_id,
    )

    assert SessionService.rotate_refresh_token(
        db,
        credentials.refresh_token,
    ) is None


def test_replay_does_not_revoke_other_sessions(
    session_context,
):

    db = session_context["db"]
    original = session_context["credentials"]

    other = SessionService.create_session(
        db,
        session_context["principal"],
    )

    SessionService.rotate_refresh_token(
        db,
        original.refresh_token,
    )

    SessionService.rotate_refresh_token(
        db,
        original.refresh_token,
    )

    assert not SessionService.is_session_active(
        db,
        original.user_id,
        original.session_id,
    )

    assert SessionService.is_session_active(
        db,
        other.user_id,
        other.session_id,
    )


def test_inactive_user_session_revoked(
    session_context,
    monkeypatch,
):

    db = session_context["db"]
    credentials = session_context["credentials"]

    monkeypatch.setattr(
        "backend.app.services.session_service."
        "load_authenticated_user",
        lambda db, user_id: None,
    )

    assert SessionService.rotate_refresh_token(
        db,
        credentials.refresh_token,
    ) is None

    assert not SessionService.is_session_active(
        db,
        credentials.user_id,
        credentials.session_id,
    )