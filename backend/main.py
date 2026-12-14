"""
main.py — FastAPI entry point
PERSONALIZED LEARNING AI — Personalized Learning Assistant
"""

from contextlib import asynccontextmanager
from logging import getLogger
from threading import Lock
from time import monotonic

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routes.auth import router as auth_router
from routes.learning import router as learning_router
from utils.supabase_client import get_supabase


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle events."""
    print(f"[INFO] PERSONALIZED LEARNING AI API starting on port {settings.PORT}")
    print(f"       Environment: {settings.ENVIRONMENT}")
    yield
    print("[INFO] PERSONALIZED LEARNING AI API shutting down")


app = FastAPI(
    title="PERSONALIZED LEARNING AI API",
    description="Personalized Learning AI Assistant powered by Gemini",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# ── CORS ──
origins = [
    "https://personalized-learning-application.vercel.app",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(learning_router, prefix="/learning", tags=["Learning"])


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "PERSONALIZED LEARNING AI API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}


_readiness_lock = Lock()
_database_ready = False
_readiness_expires_at = 0.0
_logger = getLogger(__name__)


@app.get("/ready", tags=["Health"])
def readiness():
    """Check the Supabase connection without returning any user data."""
    global _database_ready, _readiness_expires_at

    if monotonic() >= _readiness_expires_at:
        if not _readiness_lock.acquire(blocking=False):
            raise HTTPException(status_code=503, detail="Readiness check in progress")
        try:
            if monotonic() >= _readiness_expires_at:
                try:
                    get_supabase().table("users").select("id").limit(1).execute()
                    _database_ready = True
                except Exception as exc:
                    _database_ready = False
                    _logger.warning("Supabase readiness check failed (%s)", type(exc).__name__)
                _readiness_expires_at = monotonic() + 60
        finally:
            _readiness_lock.release()

    if not _database_ready:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ready"}
