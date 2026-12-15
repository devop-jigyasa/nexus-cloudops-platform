import os
import time
import socket
import logging
import secrets
from functools import lru_cache
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from pydantic import BaseModel, Field
import redis.asyncio as redis
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from .config import get_settings
from .metrics import (
    REQUEST_COUNT,
    REQUEST_LATENCY,
    ACTIVE_CONNECTIONS,
    SYSTEM_INFO,
)

settings = get_settings()
logging.basicConfig(
    level=settings.LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("nexus-api")

app = FastAPI(
    title=settings.APP_NAME, version=settings.APP_VERSION, docs_url="/api/docs"
)

# CORS: explicit origin allow-list (no wildcard, no credentials -> no cookies are used).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)

SYSTEM_INFO.labels(version=settings.APP_VERSION, environment=settings.ENVIRONMENT).set(
    1
)

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class CacheItem(BaseModel):
    key: str = Field(min_length=1, max_length=128)
    value: str = Field(max_length=1024)
    ttl: int = Field(default=3600, ge=1, le=86400)


@lru_cache()
def get_redis_client() -> redis.Redis:
    """One shared async client (with its own connection pool) per process."""
    return redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD or None,
        db=settings.REDIS_DB,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


async def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Protects write endpoints when API_KEY is configured."""
    if not settings.API_KEY:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.get("/", include_in_schema=False)
async def root():
    """Serves Mission Control UI or redirects to interactive Swagger documentation."""
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return RedirectResponse(url="/api/docs")


@app.middleware("http")
async def track_metrics_middleware(request: Request, call_next):
    ACTIVE_CONNECTIONS.inc()
    start_time = time.time()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        latency = time.time() - start_time
        # Use the route *template* (e.g. /api/v1/cache/{key}) so label cardinality
        # stays bounded; unmatched paths (404 scans) collapse into one label.
        route = request.scope.get("route")
        endpoint = getattr(route, "path", "unmatched")
        method = request.method
        REQUEST_COUNT.labels(method=method, endpoint=endpoint, status=status_code).inc()
        REQUEST_LATENCY.labels(method=method, endpoint=endpoint).observe(latency)
        ACTIVE_CONNECTIONS.dec()


@app.get("/healthz", status_code=status.HTTP_200_OK, tags=["Probes"])
async def liveness_probe():
    """Kubernetes Liveness Probe: validates the web process is responsive."""
    return {"status": "healthy", "service": settings.APP_NAME}


@app.get("/readyz", tags=["Probes"])
async def readiness_probe():
    """Kubernetes Readiness Probe: validates downstream dependencies (Redis)."""
    checks = {"redis": "disconnected"}
    is_ready = True
    try:
        if await get_redis_client().ping():
            checks["redis"] = "connected"
    except Exception as e:
        logger.warning("Readiness probe Redis ping failed: %s", str(e))
        checks["redis"] = "unavailable"
        is_ready = False

    return JSONResponse(
        status_code=(
            status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
        ),
        content={"ready": is_ready, "checks": checks},
    )


@app.get("/metrics", tags=["Observability"])
async def prometheus_metrics():
    """Prometheus Scrape Endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/v1/info", tags=["Core"])
async def system_info():
    """Returns system runtime details and node identity."""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "hostname": socket.gethostname(),
        "status": "operational",
    }


@app.get("/api/v1/cache/{key}", tags=["Storage"])
async def get_cache_value(key: str):
    """Fetches cached item from Redis."""
    if len(key) > 128:
        return JSONResponse(status_code=400, content={"error": "Key too long"})
    try:
        val = await get_redis_client().get(key)
    except Exception:
        logger.exception("Redis GET failed")
        return JSONResponse(status_code=503, content={"error": "Cache unavailable"})
    if val is None:
        return JSONResponse(status_code=404, content={"error": "Key not found"})
    return {"key": key, "value": val.decode("utf-8")}


@app.post("/api/v1/cache", tags=["Storage"], dependencies=[Depends(require_api_key)])
async def set_cache_value(item: CacheItem):
    """Stores key-value pair in Redis with TTL (validated, 1s - 24h)."""
    try:
        await get_redis_client().setex(item.key, item.ttl, item.value)
    except Exception:
        logger.exception("Redis SETEX failed")
        return JSONResponse(status_code=503, content={"error": "Cache unavailable"})
    return {"message": "Value stored successfully", "key": item.key}
