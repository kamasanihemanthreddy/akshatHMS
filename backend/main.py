# main.py
import uvicorn
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config.config import settings
from models.models import current_user_id
from models.audit  import AuditMiddleware

from routes.user            import user_routes
from routes.patient         import patient_routes
from routes.doctor          import doctor_routes
from routes.clinical        import clinical_routes
from routes.staff           import staff_routes
from routes.notifications   import notification_routes
from routes.feedback        import feedback_routes
from routes.billing_reports import billing_report_routes
from routes.rooms           import room_routes
from routes.organization    import organization_routes

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(title="Akshat HMS", version="2.0.0")

# ── CORS ───────────────────────────────────────────────────────────────────────
# Fixed: removed the broken "http://localhost/3000/" entries (port must come
# after the host with a colon, not a slash).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Audit middleware ───────────────────────────────────────────────────────────
# Fixed: AuditMiddleware must be added BEFORE the custom HTTP middleware below
# so that current_user_id is already set when the flush listeners fire.
app.add_middleware(AuditMiddleware)

# ── User-id context middleware ─────────────────────────────────────────────────
# Sets the current_user_id ContextVar for every request so the SQLAlchemy
# session flush listeners can stamp created_by / updated_by automatically.
# The actual user_id is written to request.state by get_current_user() in
# auth/auth.py — this middleware just propagates it into the ContextVar.
@app.middleware("http")
async def attach_user_to_context(request: Request, call_next):
    uid_str = getattr(request.state, "user_id", None)
    token   = None
    if uid_str:
        import uuid
        try:
            token = current_user_id.set(uuid.UUID(str(uid_str)))
        except (ValueError, AttributeError):
            pass
    try:
        response = await call_next(request)
    finally:
        if token is not None:
            current_user_id.reset(token)
    return response

# ── API routers ────────────────────────────────────────────────────────────────
# Must be included BEFORE the static mount so /api/* routes take priority.
app.include_router(user_routes)
app.include_router(patient_routes)
app.include_router(doctor_routes)
app.include_router(clinical_routes)
app.include_router(staff_routes)
app.include_router(notification_routes)
app.include_router(feedback_routes)
app.include_router(billing_report_routes)
app.include_router(room_routes)
app.include_router(organization_routes)

# ── Static files for local lab uploads ────────────────────────────────────────
# Fixed: was using "/lab-reports" which collides with the API route prefix.
# Changed to "/lab-files" to match what LocalStorage.public_url() generates.
# Fixed: settings.LAB_FILES_DIR is always a string — `if ... else None` was
# wrong and would crash Path(None) when the setting is empty.
_lab_dir = Path(settings.LAB_FILES_DIR)
_lab_dir.mkdir(parents=True, exist_ok=True)

app.mount(
    "/lab-files",
    StaticFiles(directory=str(_lab_dir), html=False),
    name="lab-files",
)
print(_lab_dir,"---------")
# ── Health check ───────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    return {"status": "ok 👍"}


# ── Entrypoint ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(settings.PORT),
        reload=True,
    )