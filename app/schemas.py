"""Pydantic request/response models."""
from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    token: str
    expires_at: float
    username: str


class ModelConfigResponse(BaseModel):
    base_url: str
    api_key: str


class AdminCreds(BaseModel):
    admin_username: str = Field(min_length=1)
    admin_password: str = Field(min_length=1)


class CreateUserRequest(AdminCreds):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)
    model_base_url: str = Field(min_length=1)
    model_api_key: str = Field(min_length=1)


class UpdateModelConfigRequest(AdminCreds):
    model_base_url: str = Field(min_length=1)
    model_api_key: str = Field(min_length=1)


class DeactivateUserRequest(AdminCreds):
    pass


class ListUsersRequest(AdminCreds):
    pass


class GetUserRequest(AdminCreds):
    pass


class UserPublic(BaseModel):
    username: str
    active: bool
    model_base_url: str
    has_model_api_key: bool
    created_at: float
    updated_at: float


class ErrorBody(BaseModel):
    error: str
    message: str
