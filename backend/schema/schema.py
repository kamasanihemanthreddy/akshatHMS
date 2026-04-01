# schema/schema.py — RBAC, User, Department
from pydantic import BaseModel, ConfigDict, field_validator
from typing import List, Optional
from datetime import datetime
import uuid

from models.enums import ActionEnum


class LoginRequest(BaseModel):
    username: str
    password: str


# ── Role ──────────────────────────────────────────────────────────────────────
class RoleCreate(BaseModel):
    name:        str
    description: Optional[str] = None

class RoleUpdate(BaseModel):
    name:        Optional[str]  = None
    description: Optional[str]  = None
    is_active:   Optional[bool] = None

class RoleRead(BaseModel):
    id:          uuid.UUID
    name:        str
    description: Optional[str] = None
    is_active:   bool
    model_config = ConfigDict(from_attributes=True)


# ── Permission ────────────────────────────────────────────────────────────────
class PermissionCreate(BaseModel):
    page:        str
    action:      ActionEnum
    description: Optional[str] = None

class PermissionUpdate(BaseModel):
    page:        Optional[str]        = None
    action:      Optional[ActionEnum] = None
    description: Optional[str]        = None
    is_active:   Optional[bool]       = None

class PermissionRead(BaseModel):
    id:          uuid.UUID
    page:        str
    action:      ActionEnum
    description: Optional[str] = None
    is_active:   bool
    model_config = ConfigDict(from_attributes=True)


# ── RolePermission ────────────────────────────────────────────────────────────
class RolePermissionCreate(BaseModel):
    role_id:       uuid.UUID
    permission_id: uuid.UUID

class RolePermissionUpdate(BaseModel):
    role_id:       Optional[uuid.UUID] = None
    permission_id: Optional[uuid.UUID] = None

class RolePermissionRead(BaseModel):
    id:            uuid.UUID
    role_id:       uuid.UUID
    permission_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)


# ── UserRole ──────────────────────────────────────────────────────────────────
class UserRoleCreate(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID

class UserRoleUpdate(BaseModel):
    user_id: Optional[uuid.UUID] = None
    role_id: Optional[uuid.UUID] = None
    model_config = ConfigDict(from_attributes=True)

class UserRoleRead(BaseModel):
    id:      uuid.UUID
    user_id: uuid.UUID
    role_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)


# ── User ──────────────────────────────────────────────────────────────────────
class UserCreate(BaseModel):
    username:  str
    password:  str
    full_name: Optional[str] = None
    email:     Optional[str] = None
    is_active: bool = True

class UserUpdate(BaseModel):
    username:  Optional[str]  = None
    full_name: Optional[str]  = None
    email:     Optional[str]  = None
    password:  Optional[str]  = None
    is_active: Optional[bool] = None
    model_config = ConfigDict(from_attributes=True)

class UserPermissionRead(BaseModel):
    page:   str
    action: ActionEnum
    model_config = ConfigDict(from_attributes=True)

class UserRoleDetailRead(BaseModel):
    name:        str
    description: Optional[str]                  = None
    permissions: Optional[List[UserPermissionRead]] = None
    model_config = ConfigDict(from_attributes=True)

class UserRead(BaseModel):
    id:               uuid.UUID
    username:         str
    full_name:        Optional[str]                  = None
    email:            Optional[str]                  = None
    is_active:        bool
    created_at:       datetime
    last_login_at:    Optional[datetime]             = None
    roles:            Optional[List[RoleRead]]       = None
    roles_list:       Optional[List[str]]            = None
    permissions:      Optional[List[PermissionRead]] = None
    permissions_list: Optional[List[str]]            = None
    profile_type:     Optional[str]                  = None
    profile_id:       Optional[uuid.UUID]            = None
    hospital_id:      Optional[uuid.UUID]            = None   # ← active branch
    model_config = ConfigDict(from_attributes=True)


# ── Department ────────────────────────────────────────────────────────────────
# hospital_id intentionally NOT here — it comes from QueryScope in the route
class DepartmentCreate(BaseModel):
    name:           str
    description:    Optional[str]       = None
    head_doctor_id: Optional[uuid.UUID] = None

class DepartmentUpdate(BaseModel):
    name:           Optional[str]       = None
    description:    Optional[str]       = None
    head_doctor_id: Optional[uuid.UUID] = None
    is_active:      Optional[bool]      = None

    @field_validator("head_doctor_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v):
        if v == "" or v == "null" or v == "undefined":
            return None
        return v

class DepartmentRead(BaseModel):
    id:             uuid.UUID
    hospital_id:    uuid.UUID
    name:           str
    description:    Optional[str]       = None
    head_doctor_id: Optional[uuid.UUID] = None
    is_active:      bool
    model_config = ConfigDict(from_attributes=True)