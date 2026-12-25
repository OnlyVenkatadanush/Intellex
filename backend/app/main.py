import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

import backend.app.infrastructure.db.graph_models  # noqa: F401
from backend.app.config import settings
from backend.app.database import engine, init_db
from backend.app.presentation.api.analytics import router as analytics_router
from backend.app.presentation.api.auth import router as auth_router
from backend.app.presentation.api.discovery import router as discovery_router
from backend.app.presentation.api.documents import router as documents_router
from backend.app.presentation.api.studio import router as studio_router
from backend.app.presentation.api.health import router as health_router
from backend.app.presentation.api.notebooks import router as notebooks_router
from backend.app.presentation.api.pdfs import router as pdfs_router
from backend.app.presentation.api.sessions import router as sessions_router
from backend.app.utils.logging_config import configure_logging
from backend.app.utils.rate_limit import limiter

configure_logging()
logger = structlog.get_logger("intellex.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "api_startup",
        environment=settings.ENVIRONMENT,
        llm_provider=settings.LLM_PROVIDER,
    )
    init_db(engine)
    yield
    logger.info("api_shutdown")


app = FastAPI(
    title="Intellex Research Idea Validator",
    description="Evidence-backed research idea validator with structured notebooks and RAG.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

cors_origins = settings.cors_origins_list
if not settings.is_production:
    for dev_origin in (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ):
        if dev_origin not in cors_origins:
            cors_origins.append(dev_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
    request.state.correlation_id = correlation_id
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(correlation_id=correlation_id)

    start_time = time.monotonic()
    response: Response = await call_next(request)
    elapsed_ms = int((time.monotonic() - start_time) * 1000)

    response.headers["X-Correlation-ID"] = correlation_id
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)

    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=elapsed_ms,
    )
    return response


if settings.ENABLE_PROMETHEUS:
    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

app.include_router(auth_router)
app.include_router(sessions_router)
app.include_router(documents_router)
app.include_router(pdfs_router)
app.include_router(discovery_router)
app.include_router(studio_router)
app.include_router(notebooks_router)
app.include_router(health_router)
app.include_router(analytics_router)


@app.get("/", tags=["root"])
async def root():
    return {
        "status": "online",
        "service": "Intellex Research API",
        "version": "2.0.0",
        "environment": settings.ENVIRONMENT,
        "docs": "/api/docs" if not settings.is_production else None,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=not settings.is_production,
        log_level="info",
    )
