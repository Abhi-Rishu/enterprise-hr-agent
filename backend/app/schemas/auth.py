from typing import Literal

from pydantic import BaseModel, Field, SecretStr


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: SecretStr = Field(max_length=1024)


class CurrentUserResponse(BaseModel):
    user_id: int
    email: str
    role: str
    employee_id: int | None
    permissions: list[str]


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: CurrentUserResponse