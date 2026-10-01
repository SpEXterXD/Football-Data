"""Health endpoint: DB + Redis reachability, mode announcement."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.schemas.api import HealthOut
from app.services.api_football.cache import ResponseCache

router = APIRouter()


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    settings = get_settings()
    database = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("select 1"))
    except Exception:
        database = "unavailable"
    cache = ResponseCache.from_settings(settings)
    redis = "ok" if cache.ping() else ("disabled" if settings.demo_mode else "unavailable")
    status = "ok" if database == "ok" else "degraded"
    return HealthOut(
        status=status,
        demo_mode=settings.demo_mode,
        database=database,
        redis=redis,
        version=settings.app_version,
    )
