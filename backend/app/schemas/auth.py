from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr


class LoginRequest(BaseModel):

    email: str = Field(
        min_length=3,
        max_length=255,
    )

    password: SecretStr = Field(
        max_length=1024,
    )


class RefreshRequest(BaseModel):

    refresh_token: SecretStr = Field(
        max_length=256,
    )


class CurrentUserResponse(BaseModel):

    user_id: int
    email: str
    role: str
    employee_id: int | None
    permissions: list[str]


class LoginResponse(BaseModel):

    access_token: str = Field(repr=False)
    refresh_token: str = Field(repr=False)

    token_type: Literal["bearer"] = "bearer"

    expires_in: int
    refresh_expires_at: datetime

    session_id: UUID

    user: CurrentUserResponse