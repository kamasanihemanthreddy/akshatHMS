from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from models.models import current_user_id
import uuid

class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        uid_str = getattr(request.state, "user_id", None)
        token   = current_user_id.set(
            uuid.UUID(uid_str) if uid_str else None
        )
        try:
            return await call_next(request)
        finally:
            current_user_id.reset(token) 