# auth/auth.py
import jwt
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, joinedload

from config.config import settings
from database.database import get_db
from models.models import (
    User, UserRole, UserHospital, Role, RolePermission,
    current_user_id, current_hospital_id,
)

JWT_REFRESH_SECRET          = settings.JWT_REFRESH_SECRET
JWT_ACCESS_SECRET           = settings.JWT_ACCESS_SECRET
JWT_ALGORITHM               = settings.JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS   = settings.REFRESH_TOKEN_EXPIRE_DAYS

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# ─────────────────────────────────────────────────────────────────────────────
# QueryScope
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class QueryScope:
    user_id:      uuid.UUID
    hospital_id:  uuid.UUID
    profile_type: str
    profile_id:   Optional[uuid.UUID]
    roles:        list[str]
    permissions:  list[str]

    @property
    def is_doctor(self)       -> bool: return self.profile_type == "doctor"
    @property
    def is_staff(self)        -> bool: return self.profile_type == "staff"
    @property
    def is_patient(self)      -> bool: return self.profile_type == "patient"
    @property
    def is_super_admin(self)  -> bool: return "super_admin" in self.roles
    @property
    def is_admin(self)        -> bool: return "admin" in self.roles or self.is_super_admin
    @property
    def is_nurse(self)        -> bool: return "nurse" in self.roles
    @property
    def is_receptionist(self) -> bool: return "receptionist" in self.roles
    @property
    def is_lab_tech(self)     -> bool: return "lab_tech" in self.roles
    @property
    def is_pharmacist(self)   -> bool: return "pharmacist" in self.roles
    @property
    def is_billing_staff(self)-> bool: return "billing_staff" in self.roles

    def has_permission(self, page: str, action: str) -> bool:
        return f"{page}:{action}" in self.permissions


# ─────────────────────────────────────────────────────────────────────────────
# Token creation
# ─────────────────────────────────────────────────────────────────────────────

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire    = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, JWT_ACCESS_SECRET, algorithm=JWT_ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire    = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, JWT_REFRESH_SECRET, algorithm=JWT_ALGORITHM)


# ─────────────────────────────────────────────────────────────────────────────
# Token decoding
# ─────────────────────────────────────────────────────────────────────────────

def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_ACCESS_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access token has expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {e}")
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong token type")
    return payload


def decode_refresh_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_REFRESH_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid refresh token: {e}")
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong token type")
    return payload


# ─────────────────────────────────────────────────────────────────────────────
# get_current_user
# ─────────────────────────────────────────────────────────────────────────────

def get_current_user(
    request:      Request,
    access_token: str     = Cookie(None),
    db:           Session = Depends(get_db),
) -> User:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    payload = decode_access_token(access_token)

    user_id: str = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject")

    request.state.user_id     = user_id
    request.state.hospital_id = payload.get("hospital_id")

    try:
        current_user_id.set(uuid.UUID(user_id))
    except Exception:
        pass

    # Only set hospital context var if we have a real hospital_id
    try:
        h_id = payload.get("hospital_id")
        if h_id:
            current_hospital_id.set(uuid.UUID(h_id))
    except Exception:
        pass

    user = db.query(User).filter(
        User.id         == user_id,
        User.is_active  == True,
        User.is_deleted == False,
    ).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found, inactive or deleted",
        )

    user._profile_type  = payload.get("profile_type",  "unknown")
    user._profile_id    = payload.get("profile_id",    None)
    user._hospital_id   = payload.get("hospital_id",   None)
    user._roles         = payload.get("roles",         [])
    user._permissions   = payload.get("permissions_list", [])

    return user


# ─────────────────────────────────────────────────────────────────────────────
# get_scope
# ─────────────────────────────────────────────────────────────────────────────

def get_scope(
    request:      Request,
    access_token: str     = Cookie(None),
    db:           Session = Depends(get_db),
) -> QueryScope:
    user            = get_current_user(request, access_token, db)
    hospital_id_str = getattr(user, "_hospital_id", None)
    roles           = getattr(user, "_roles", [])
    is_super        = "super_admin" in roles

    # Every user — including superadmin — must have a hospital context
    # to perform any data operation. Superadmin gets their context via
    # the branch switcher (/api/switch-hospital), which reissues the token.
    if not hospital_id_str:
        if is_super:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "No hospital context. Use the branch switcher "
                    "to select a hospital before performing this action."
                ),
            )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No hospital context in token. Please log in again.",
        )
    if hospital_id_str is None and not is_super:
        raise HTTPException(status_code=400, detail="No hospital context. Please select a branch.")
    hospital_id = uuid.UUID(hospital_id_str)

    # Belt-and-suspenders: ensure context var is always set before any flush
    try:
        current_hospital_id.set(hospital_id)
    except Exception:
        pass

    profile_id_str = getattr(user, "_profile_id", None)

    return QueryScope(
        user_id      = user.id,
        hospital_id  = hospital_id,
        profile_type = getattr(user, "_profile_type", "unknown"),
        profile_id   = uuid.UUID(profile_id_str) if profile_id_str else None,
        roles        = roles,
        permissions  = getattr(user, "_permissions", []),
    )


# ─────────────────────────────────────────────────────────────────────────────
# has_permission
# ─────────────────────────────────────────────────────────────────────────────

def has_permission(page: str, action: str):
    def checker(
        request:      Request,
        access_token: str = Cookie(None),
    ) -> None:
        if not access_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        payload      = decode_access_token(access_token)
        perms: list  = payload.get("permissions_list", [])
        required     = f"{page}:{action}"
        if required not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: {required}",
            )
    return checker