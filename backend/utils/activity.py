# utils/activity.py
from __future__ import annotations
import uuid
from typing import Optional
from fastapi import Request
from sqlalchemy.orm import Session
from models.models import UserActivity


def log_activity(
    db:          Session,
    user_id:     uuid.UUID,
    action:      str,
    description: str                = "",
    request:     Optional[Request]  = None,
    hospital_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Insert a UserActivity row.
    Never raises — logging failures must never crash the main request flow.

    Usage:
        log_activity(db, user.id, "create_patient",
                     f"Created patient {name}", request, scope.hospital_id)
    """
    try:
        ip         = None
        user_agent = None

        if request:
            forwarded  = request.headers.get("X-Forwarded-For")
            ip         = (
                forwarded.split(",")[0].strip() if forwarded
                else request.client.host if request.client
                else None
            )
            user_agent = request.headers.get("User-Agent")

        entry = UserActivity(
            user_id     = user_id,
            hospital_id = hospital_id,
            action      = action,
            description = description,
            ip_address  = ip,
            user_agent  = user_agent,
        )
        db.add(entry)
        db.commit()
    except Exception as exc:
        db.rollback()
        from utils.logger import setup_logger
        setup_logger().warning(f"log_activity failed: {exc}")