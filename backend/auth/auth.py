import time
import jwt
from fastapi import Depends, HTTPException, status, Request
from config.config import settings
from models.models import User,Permission, RolePermission, UserRole, Role
from database.database import get_db  # Your DB session provider
from sqlalchemy.orm import Session
import uuid
from datetime import datetime, timedelta, timezone
from fastapi.security import OAuth2PasswordBearer

JWT_REFRESH_SECRET = settings.JWT_REFRESH_SECRET
JWT_ACCESS_SECRET = settings.JWT_ACCESS_SECRET
JWT_ALGORITHM = settings.JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_ACCESS_SECRET, algorithm=JWT_ALGORITHM)

def create_refresh_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_REFRESH_SECRET, algorithm=JWT_ALGORITHM)

def decode_jwt(token: str, secret: str):
    try:
        return jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

def decode_access_token(token: str):
    """decodes the access token and checjs if it is valid and returns the payload"""
    payload =  jwt.decode(token, JWT_ACCESS_SECRET, algorithms=[JWT_ALGORITHM])
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token")
    expir = payload.get("exp")
    if expir and datetime.fromtimestamp(expir, timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access token has expired")
    return payload

def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    try:
        payload = decode_access_token(token)
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        request.state.user_id = user_id 
    except Exception as e:
        print(e)
        raise HTTPException(status_code=401, detail="Could not validate credentials")

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

def has_permission(page: str, action: str):
    def checker(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        # Get all permissions the user has
        user_permissions = db.query(Permission).join(RolePermission).join(Role).join(UserRole).\
            filter(UserRole.user_id == user.id).all()

        if not any(p.page == page and p.action == action for p in user_permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied to {action} on {page}"
            )
    return checker

