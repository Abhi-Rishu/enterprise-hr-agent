from uuid import uuid4

import pytest
import os

from fastapi import HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from pydantic import SecretStr

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.app.api.dependencies import get_current_user
from backend.app.api.v1.auth import login, me
from backend.app.core.config import settings
from backend.app.core.security import (
    decode_access_token,
    hash_password,
)
from backend.app.main import app
from backend.app.models import Role, User
from backend.app.schemas.auth import LoginRequest
from backend.migration_config import get_migration_url


TEST_PASSWORD = "Test-only-password-123!"


@pytest.fixture
def auth_context(monkeypatch):

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr("test-secret-" + "x" * 48),
    )

    url = make_url(get_migration_url())

    assert url.host in {"localhost", "127.0.0.1"}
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

    engine = create_engine(
        url,
        poolclass=NullPool,
    )

    unique_id = uuid4().hex

    active_email = f"test-{unique_id}@vertex.example"
    inactive_email = f"disabled-{unique_id}@vertex.example"

    try:

        with engine.connect() as connection:

            transaction = connection.begin()

            try:

                role_id = connection.execute(
                    select(Role.id).where(
                        Role.name == "admin"
                    )
                ).scalar_one()

                password_hash = hash_password(
                    TEST_PASSWORD
                )

                user_id = connection.execute(
                    User.__table__.insert()
                    .values(
                        email=active_email,
                        password_hash=password_hash,
                        role_id=role_id,
                        employee_id=None,
                        is_active=True,
                    )
                    .returning(User.id)
                ).scalar_one()

                connection.execute(
                    User.__table__.insert().values(
                        email=inactive_email,
                        password_hash=password_hash,
                        role_id=role_id,
                        employee_id=None,
                        is_active=False,
                    )
                )

                connection.execute(
                    text("SET LOCAL ROLE workforceiq_app")
                )

                with Session(
                    bind=connection,
                    join_transaction_mode="create_savepoint",
                ) as db:

                    yield {
                        "db": db,
                        "user_id": user_id,
                        "email": active_email,
                        "inactive_email": inactive_email,
                    }

            finally:
                transaction.rollback()

    finally:
        engine.dispose()


def test_successful_login(auth_context):

    result = login(
        data=LoginRequest(
            email=auth_context["email"],
            password=TEST_PASSWORD,
        ),
        response=Response(),
        db=auth_context["db"],
    )

    assert result.token_type == "bearer"
    assert result.user.role == "admin"
    assert result.user.user_id == auth_context["user_id"]

    assert decode_access_token(
        result.access_token
    ) == auth_context["user_id"]


def test_invalid_credentials(auth_context):

    attempts = [
        (
            auth_context["email"],
            "incorrect-password",
        ),
        (
            "nonexistent-account@vertex.example",
            TEST_PASSWORD,
        ),
    ]

    for email, password in attempts:

        with pytest.raises(HTTPException) as error:

            login(
                data=LoginRequest(
                    email=email,
                    password=password,
                ),
                response=Response(),
                db=auth_context["db"],
            )

        assert error.value.status_code == 401
        assert (
            error.value.detail
            == "Invalid authentication credentials."
        )


def test_disabled_account(auth_context):

    with pytest.raises(HTTPException) as error:

        login(
            data=LoginRequest(
                email=auth_context["inactive_email"],
                password=TEST_PASSWORD,
            ),
            response=Response(),
            db=auth_context["db"],
        )

    assert error.value.status_code == 401


def test_current_authenticated_user(auth_context):

    result = login(
        data=LoginRequest(
            email=auth_context["email"],
            password=TEST_PASSWORD,
        ),
        response=Response(),
        db=auth_context["db"],
    )

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=result.access_token,
    )

    principal = get_current_user(
        credentials=credentials,
        db=auth_context["db"],
    )

    user = me(
        response=Response(),
        current_user=principal,
    )

    assert user.email == auth_context["email"]
    assert user.role == "admin"
    assert user.employee_id is None
    assert len(user.permissions) > 0

    assert user.permissions == result.user.permissions


def test_missing_token(auth_context):

    with pytest.raises(HTTPException) as error:

        get_current_user(
            credentials=None,
            db=auth_context["db"],
        )

    assert error.value.status_code == 401


def test_invalid_token(auth_context):

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="invalid.jwt.token",
    )

    with pytest.raises(HTTPException) as error:

        get_current_user(
            credentials=credentials,
            db=auth_context["db"],
        )

    assert error.value.status_code == 401


def test_authentication_openapi_routes():

    with TestClient(app) as client:

        response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/me" in paths


def test_malformed_login_does_not_echo_password():

    private_value = "private-test-value"

    with TestClient(app) as client:

        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@vertex.example",
                "password": {
                    "value": private_value
                },
            },
        )

    assert response.status_code == 422
    assert private_value not in response.text
    assert response.json() == {
        "detail": "Invalid request data."
    }