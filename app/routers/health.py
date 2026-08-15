import time
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.schemas import HealthResponse
from app.services import embedding_service
from app.config import get_settings

router = APIRouter(tags=["health"])
settings = get_settings()

_start_time = time.time()


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    # DB check
    try:
        db.execute(text("SELECT 1"))
        db_status = "up"
    except Exception:
        db_status = "down"

    # vector db check - just make sure chroma collection is reachable
    try:
        embedding_service._get_collection()
        vector_status = "up"
    except Exception:
        vector_status = "down"

    # reflects whether a real AI provider key is configured in this env
    ai_status = "up" if settings.AI_PROVIDER_API_KEY else "fallback_only"

    overall = "healthy" if db_status == "up" and vector_status == "up" else "degraded"

    return HealthResponse(
        status=overall,
        database=db_status,
        ai_service=ai_status,
        vector_database=vector_status,
        uptime_seconds=round(time.time() - _start_time, 2),
    )
