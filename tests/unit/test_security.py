from datetime import datetime, timedelta, UTC
from uuid import uuid4

import jwt
import pytest

from pydantic import SecretStr

from backend.app.core.config import settings

from backend.app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    get_jwt_signing_key,
    InvalidAccessToken
)


TEST_PASSWORD = "Synthetic-Test-Password-2026!"

TEST_SECRET = "unit-test-only-" + "x" * 48


@pytest.fixture(autouse=True)
def security_settings(monkeypatch):

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr(TEST_SECRET)
    )

    monkeypatch.setattr(
        settings,
        "jwt_issuer",
        "workforceiq-test"
    )

    monkeypatch.setattr(
        settings,
        "jwt_audience",
        "workforceiq-test-client"
    )

    monkeypatch.setattr(
        settings,
        "jwt_access_token_minutes",
        15
    )


def valid_claims():

    now = datetime.now(UTC)

    return {
        "sub": "101",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=15),
        "jti": str(uuid4()),
        "token_type": "access"
    }


def make_token(claims, key=None):

    return jwt.encode(
        claims,
        key or get_jwt_signing_key(),
        algorithm="HS256"
    )


# ==========================================================
# Password security tests
# ==========================================================

def test_password_hash_roundtrip():

    stored_hash = hash_password(TEST_PASSWORD)

    assert stored_hash != TEST_PASSWORD

    assert verify_password(
        TEST_PASSWORD,
        stored_hash
    )


def test_unique_password_salts():

    first = hash_password(TEST_PASSWORD)

    second = hash_password(TEST_PASSWORD)

    assert first != second


def test_wrong_password_rejected():

    stored_hash = hash_password(TEST_PASSWORD)

    assert verify_password(
        "incorrect-password",
        stored_hash
    ) is False


def test_short_password_rejected():

    with pytest.raises(ValueError):

        hash_password("short")


def test_malformed_or_disabled_hash_rejected():

    assert not verify_password(
        TEST_PASSWORD,
        "invalid-hash"
    )

    assert not verify_password(
        TEST_PASSWORD,
        "!disabled-historical-account"
    )


# ==========================================================
# JWT security tests
# ==========================================================

def test_access_token_roundtrip():

    token = create_access_token(101)

    assert decode_access_token(token) == 101


def test_expired_token_rejected():

    claims = valid_claims()

    old_time = datetime.now(UTC) - timedelta(hours=1)

    claims["iat"] = old_time
    claims["nbf"] = old_time

    claims["exp"] = old_time + timedelta(minutes=15)

    token = make_token(claims)

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)


def test_wrong_signature_rejected():

    token = make_token(
        valid_claims(),
        key="different-test-signing-key-" + "z" * 40
    )

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)


def test_wrong_issuer_and_audience_rejected():

    for claim in ("iss", "aud"):

        claims = valid_claims()

        claims[claim] = "unauthorized-value"

        token = make_token(claims)

        with pytest.raises(InvalidAccessToken):

            decode_access_token(token)


def test_invalid_token_type_rejected():

    claims = valid_claims()

    claims["token_type"] = "refresh"

    token = make_token(claims)

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)


def test_unsigned_token_rejected():

    token = jwt.encode(
        valid_claims(),
        key="",
        algorithm="none"
    )

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)


def test_invalid_claims_rejected():

    claims = valid_claims()

    claims.pop("exp")

    token = make_token(claims)

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)

    claims = valid_claims()

    claims["sub"] = "-1"

    token = make_token(claims)

    with pytest.raises(InvalidAccessToken):

        decode_access_token(token)