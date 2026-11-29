"""系统管理相关 Schema：用户、角色。"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.permissions import PermissionCode


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=6, max_length=128)
    real_name: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    role_ids: list[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    real_name: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None


class UserRolesUpdate(BaseModel):
    role_ids: list[int] = Field(min_length=1)


class PasswordUpdate(BaseModel):
    new_password: str = Field(min_length=6, max_length=128)


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=255)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=255)


class RolePermissionsUpdate(BaseModel):
    # 用枚举校验：非法权限码直接 422
    permission_codes: list[PermissionCode] = Field(min_length=1)
