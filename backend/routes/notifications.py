# routes/notifications.py
import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from auth.auth import decode_access_token, get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Notification, User
from models.enums import NotificationTypeEnum
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()

# ── In-process SSE broker ─────────────────────────────────────────────────────
# user_id (str) → list of asyncio.Queue
# Swap for Redis pub/sub in multi-process deployments.
_subscribers: dict[str, list[asyncio.Queue]] = {}


def _add_subscriber(user_id: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    _subscribers.setdefault(user_id, []).append(q)
    return q


def _remove_subscriber(user_id: str, q: asyncio.Queue) -> None:
    subs = _subscribers.get(user_id, [])
    try:
        subs.remove(q)
    except ValueError:
        pass
    if not subs:
        _subscribers.pop(user_id, None)


async def _push_to_user(user_id: str, payload: dict) -> None:
    for q in list(_subscribers.get(user_id, [])):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            pass


# ── Public helper called by other routes ─────────────────────────────────────
async def create_notification(
    db:          Session,
    user_id:     uuid.UUID,
    notif_type:  NotificationTypeEnum,
    title:       str,
    message:     str,
    hospital_id: Optional[uuid.UUID] = None,   # ← added
) -> Notification:
    """
    Persist a Notification and push it to any open SSE connections.
    Pass hospital_id from scope whenever available.
    """
    notif = Notification(
        user_id     = user_id,
        hospital_id = hospital_id,
        type        = notif_type,
        title       = title,
        message     = message,
        is_read     = False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    await _push_to_user(str(user_id), _serialize(notif))
    return notif


def _serialize(n: Notification) -> dict:
    return {
        "id":         str(n.id),
        "type":       n.type.value if n.type else None,
        "title":      n.title,
        "message":    n.message,
        "is_read":    n.is_read,
        "read_at":    n.read_at.isoformat()    if n.read_at    else None,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


# ── SSE stream ────────────────────────────────────────────────────────────────
@router.get("/api/notifications/stream")
async def notification_stream(
    request:      Request,
    access_token: str     = Cookie(None),
    db:           Session = Depends(get_db),
):
    if not access_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = decode_access_token(access_token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")

    async def event_generator() -> AsyncGenerator[str, None]:
        q = _add_subscriber(user_id)
        try:
            # Send unread count immediately on connect
            unread = db.query(func.count(Notification.id)).filter(
                Notification.user_id == user_id,
                Notification.is_read == False,
            ).scalar() or 0
            yield f"event: connected\ndata: {json.dumps({'unread_count': unread})}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(q.get(), timeout=25)
                    yield f"event: notification\ndata: {json.dumps(item)}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            _remove_subscriber(user_id, q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


# ── REST endpoints ────────────────────────────────────────────────────────────

@router.get("/api/notifications", status_code=200)
async def list_notifications(
    scope:    QueryScope    = Depends(get_scope),
    db:       Session       = Depends(get_db),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(20, ge=1, le=100),
    unread:   Optional[bool]= Query(None),
    user:     User          = Depends(get_current_user),
):
    # Scoped to the current user — hospital filter optional
    base_q = db.query(Notification).filter(Notification.user_id == user.id)

    if unread is True:
        base_q = base_q.filter(Notification.is_read == False)
    elif unread is False:
        base_q = base_q.filter(Notification.is_read == True)

    total        = base_q.count()
    unread_count = db.query(func.count(Notification.id)).filter(
        Notification.user_id == user.id,
        Notification.is_read == False,
    ).scalar() or 0

    items = (
        base_q
        .order_by(Notification.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return JSONResponse({
        "result":       [_serialize(n) for n in items],
        "total_count":  total,
        "unread_count": unread_count,
    })


@router.patch("/api/notifications/{notif_id}/read", status_code=200)
async def mark_read(
    notif_id: str,
    db:       Session = Depends(get_db),
    user:     User    = Depends(get_current_user),
):
    n = db.query(Notification).filter(
        Notification.id      == notif_id,
        Notification.user_id == user.id,
    ).first()
    if not n:
        raise HTTPException(404, "Notification not found")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    db.commit()
    return JSONResponse({"success": True})


@router.post("/api/notifications/read-all", status_code=200)
async def mark_all_read(
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    db.query(Notification).filter(
        Notification.user_id == user.id,
        Notification.is_read == False,
    ).update({"is_read": True, "read_at": datetime.now(timezone.utc)},
             synchronize_session=False)
    db.commit()
    return JSONResponse({"success": True})


@router.delete("/api/notifications/{notif_id}", status_code=200)
async def delete_notification(
    notif_id: str,
    db:       Session = Depends(get_db),
    user:     User    = Depends(get_current_user),
):
    n = db.query(Notification).filter(
        Notification.id      == notif_id,
        Notification.user_id == user.id,
    ).first()
    if not n:
        raise HTTPException(404, "Notification not found")
    db.delete(n)
    db.commit()
    return JSONResponse({"success": True})


@router.delete("/api/notifications", status_code=200)
async def clear_all_notifications(
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    db.query(Notification).filter(
        Notification.user_id == user.id
    ).delete(synchronize_session=False)
    db.commit()
    return JSONResponse({"success": True})


notification_routes = router