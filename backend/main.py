from fastapi import FastAPI, Request
from routes.user import user_routes
from routes.patient import patient_routes
from routes.doctor import doctor_routes
from config.config import settings
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from models.models import current_user_id

app=FastAPI()
origins = [
    "http://localhost",
    "http://localhost:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(user_routes)
app.include_router(patient_routes)
app.include_router(doctor_routes)


# Replace this with your real auth
async def get_current_user_id_from_request(request: Request):
    # Example: if you store user on request.state by your auth dependency
    user = getattr(request.state, "user_id", None)
    return user if user else None

@app.middleware("http")
async def attach_user_to_context(request: Request, call_next):
    uid = await get_current_user_id_from_request(request)
    token = None
    if uid:
        token = current_user_id.set(uid)
    try:
        response = await call_next(request)
    finally:
        # Restore previous value for safety in async contexts
        if token is not None:
            current_user_id.reset(token)
    return response

@app.get('/health')
async def health_check():
    return {'status':'ok 👍 '}


if __name__ == "__main__":
    port = int(settings.PORT)

    app_module = "main:app"
    uvicorn.run(app_module, host="0.0.0.0", port=port, reload=True)
