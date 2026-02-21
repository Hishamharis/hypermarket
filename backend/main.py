"""Hypermarket Management System — FastAPI Application."""
import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.database import engine, Base
from app.core.redis import get_redis, close_redis

# ── Structlog configuration ──────────────────────────────────────────
if settings.ENVIRONMENT == "production":
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),
    )
else:
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(10),
    )

logger = structlog.get_logger()

# ── Rate limiter ─────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])


# ── Lifespan ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create tables, verify Redis. Shutdown: close connections."""
    logger.info("Starting Hypermarket Management System")

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified")

    # Auto-seed on first startup
    try:
        from app.seed import seed
        await seed()
    except Exception as e:
        logger.warning("Seed skipped or failed", error=str(e))

    # Ping Redis
    try:
        redis = await get_redis()
        await redis.ping()
        logger.info("Redis connection verified")
    except Exception as e:
        logger.warning("Redis connection failed", error=str(e))

    yield

    # Shutdown
    await close_redis()
    await engine.dispose()
    logger.info("Shutdown complete")


# ── App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Hypermarket Management System",
    description="Production-grade hypermarket POS, inventory, and management platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ── Middleware ────────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Add security headers to every response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.ENVIRONMENT == "production":
        response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Log every request with method, path, duration, and status."""
    start = time.time()
    response = await call_next(request)
    duration_ms = round((time.time() - start) * 1000, 2)
    logger.info(
        "request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
        ip=request.client.host if request.client else "unknown",
    )
    return response


# ── Static files ─────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")

# ── Routers ──────────────────────────────────────────────────────────
from app.api.routes import auth, health, products, categories, suppliers, inventory, purchases, transfers, pos, branches, reports, discounts  # noqa: E402
from app.websockets import pos_ws  # noqa: E402

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(health.router, prefix="/api", tags=["Health"])
app.include_router(branches.router, prefix="/api/branches", tags=["Branches"])
app.include_router(products.router, prefix="/api/products", tags=["Products"])
app.include_router(categories.router, prefix="/api/categories", tags=["Categories"])
app.include_router(suppliers.router, prefix="/api/suppliers", tags=["Suppliers"])
app.include_router(inventory.router, prefix="/api/inventory", tags=["Inventory"])
app.include_router(purchases.router, prefix="/api/purchases", tags=["Purchase Orders"])
app.include_router(transfers.router, prefix="/api/transfers", tags=["Stock Transfers"])
app.include_router(pos.router, prefix="/api/pos", tags=["POS"])
app.include_router(discounts.router, prefix="/api/discounts", tags=["Discounts"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])
app.include_router(pos_ws.router, tags=["WebSocket"])


# ── Exception handlers ───────────────────────────────────────────────
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    logger.error("Internal server error", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
