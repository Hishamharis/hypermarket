"""Health check endpoint."""
from fastapi import APIRouter
from app.core.database import engine
from app.core.redis import get_redis

router = APIRouter()


@router.get("/health")
async def health_check():
    """Check database and Redis connectivity."""
    status = {"status": "ok", "db": False, "redis": False, "version": "1.0.0"}

    # Check DB
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        status["db"] = True
    except Exception:
        status["status"] = "degraded"

    # Check Redis
    try:
        redis = await get_redis()
        await redis.ping()
        status["redis"] = True
    except Exception:
        status["status"] = "degraded"

    return status
