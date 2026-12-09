from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import ORMModel


class RegisterRequest(ORMModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(ORMModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(ORMModel):
    refresh_token: str = Field(min_length=32, max_length=256)


class ProfileUpdate(ORMModel):
    full_name: str = Field(min_length=1, max_length=255)


class PasswordChangeRequest(ORMModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class UserResponse(ORMModel):
    id: UUID
    full_name: str
    email: EmailStr
    avatar: str | None
    created_at: datetime


class TokenResponse(ORMModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse
