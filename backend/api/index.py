"""Vercel entry point. Only HTTP endpoints are used by the hosted client."""
import os
from fastapi.responses import JSONResponse
from app.main import app
from app.database import get_database


@app.middleware("http")
async def require_cloud_configuration(request, call_next):
    if request.url.path.startswith(("/api/auth", "/api/dashboard", "/api/history", "/api/activity", "/api/interviews", "/api/resume", "/api/reports", "/api/emotion")):
        if not os.getenv("MONGODB_URL") or not os.getenv("SECRET_KEY"):
            return JSONResponse({"detail": "Account services are awaiting cloud database configuration."}, status_code=503)
    return await call_next(request)


@app.get("/api/health")
async def health():
    connected = False
    if os.getenv("MONGODB_URL"):
        try:
            await get_database().command("ping")
            connected = True
        except Exception:
            pass
    return {"api": "online", "database": "connected" if connected else "unavailable",
            "accounts_ready": connected and bool(os.getenv("SECRET_KEY"))}
