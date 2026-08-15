import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import Base, engine
from app.logging_config import setup_logging, get_logger
from app.routers import documents, search, health

settings = get_settings()
setup_logging()
logger = get_logger(__name__)

# creates tables if they don't exist - fine for this assessment,
# a real project would use Alembic migrations instead.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-powered document upload, classification, and semantic search API",
    version="1.0.0",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration_ms = round((time.time() - start) * 1000, 2)
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({duration_ms}ms)")
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.url.path}: {exc}")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(documents.router)
app.include_router(search.router)
app.include_router(health.router)


@app.get("/")
def root():
    return {"service": settings.PROJECT_NAME, "docs": "/docs"}
