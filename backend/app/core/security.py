import hashlib
import hmac
import secrets

from datetime import datetime, timedelta, UTC
from uuid import uuid4

import jwt

from backend.app.core.config import settings

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4


# ==========================================================
# Password hashing configuration
# ==========================================================

HASH_SCHEME = "pbkdf2_sha256"

PBKDF2_ITERATIONS = 600_000

MAX_PBKDF2_ITERATIONS = 2_000_000

SALT_BYTES = 16

DERIVED_KEY_BYTES = 32

MIN_PASSWORD_LENGTH = 15

MAX_PASSWORD_BYTES = 1024


# ==========================================================
# JWT configuration
# ==========================================================

JWT_ALGORITHM = "HS256"


class InvalidAccessToken(ValueError):

    pass


# ==========================================================
# Password hashing
# ==========================================================

def hash_password(password: str) -> str:

    if not isinstance(password, str):

        raise ValueError("Password must be a string.")

    if len(password) < MIN_PASSWORD_LENGTH:

        raise ValueError(
            "Password must contain at least 15 characters."
        )

    password_bytes = password.encode("utf-8")

    if len(password_bytes) > MAX_PASSWORD_BYTES:

        raise ValueError("Password is too long.")

    salt = secrets.token_bytes(SALT_BYTES)

    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        PBKDF2_ITERATIONS,
        dklen=DERIVED_KEY_BYTES
    )

    return (
        f"{HASH_SCHEME}$"
        f"{PBKDF2_ITERATIONS}$"
        f"{salt.hex()}$"
        f"{derived_key.hex()}"
    )


# ==========================================================
# Password verification
# ==========================================================

def verify_password(
    password: str,
    stored_hash: str
) -> bool:

    try:

        if not isinstance(password, str):

            return False

        password_bytes = password.encode("utf-8")

        if (
            not password_bytes
            or len(password_bytes) > MAX_PASSWORD_BYTES
        ):

            return False

        scheme, iterations, salt_hex, hash_hex = (
            stored_hash.split("$")
        )

        if scheme != HASH_SCHEME:

            return False

        iterations = int(iterations)

        if not (
            PBKDF2_ITERATIONS
            <= iterations
            <= MAX_PBKDF2_ITERATIONS
        ):

            return False

        salt = bytes.fromhex(salt_hex)

        expected_hash = bytes.fromhex(hash_hex)

        if (
            len(salt) != SALT_BYTES
            or len(expected_hash) != DERIVED_KEY_BYTES
        ):

            return False

        calculated_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password_bytes,
            salt,
            iterations,
            dklen=DERIVED_KEY_BYTES
        )

        return hmac.compare_digest(
            calculated_hash,
            expected_hash
        )

    except (
        ValueError,
        TypeError,
        AttributeError,
        OverflowError
    ):

        return False


# ==========================================================
# Obtain JWT signing secret
# ==========================================================

def get_jwt_signing_key() -> str:

    if settings.jwt_secret is None:

        raise RuntimeError(
            "JWT signing secret is not configured."
        )

    key = settings.jwt_secret.get_secret_value()

    if len(key.encode("utf-8")) < 32:

        raise RuntimeError(
            "JWT signing secret is too short."
        )

    return key


# ==========================================================
# Generate access token
# ==========================================================

def create_access_token(
    user_id: int,
    session_id: UUID | None = None,
) -> str:

    if type(user_id) is not int or user_id <= 0:
        raise ValueError("Invalid user ID.")

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(
            minutes=settings.jwt_access_token_minutes
        ),
        "jti": str(uuid4()),
        "token_type": "access",
    }

    if session_id is not None:
        payload["sid"] = str(session_id)

    return jwt.encode(
        payload,
        get_jwt_signing_key(),
        algorithm="HS256",
    )


# ==========================================================
# Validate access token
# ==========================================================

def decode_access_token(token: str) -> int:

    if not isinstance(token, str) or len(token) > 4096:

        raise InvalidAccessToken("Invalid access token.")

    signing_key = get_jwt_signing_key()

    try:

        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[JWT_ALGORITHM],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "nbf",
                    "exp",
                    "jti",
                    "token_type"
                ],
                "strict_aud": True
            }
        )

    except jwt.InvalidTokenError as exc:

        raise InvalidAccessToken(
            "Invalid or expired access token."
        ) from exc

    if payload.get("token_type") != "access":

        raise InvalidAccessToken("Invalid token type.")

    subject = payload.get("sub")

    if (
        not isinstance(subject, str)
        or not subject.isascii()
        or not subject.isdecimal()
    ):

        raise InvalidAccessToken("Invalid token subject.")

    user_id = int(subject)

    if user_id <= 0 or str(user_id) != subject:

        raise InvalidAccessToken("Invalid token subject.")

    return user_id

def decode_session_access_token(
    token: str,
) -> tuple[int, UUID]:

    user_id = decode_access_token(token)

    signing_key = get_jwt_signing_key()

    try:

        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require": ["sid"],
            },
        )

        session_id = UUID(payload["sid"])

    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        AttributeError,
    ) as exc:

        raise InvalidAccessToken(
            "Invalid access token."
        ) from exc

    return user_id, session_id