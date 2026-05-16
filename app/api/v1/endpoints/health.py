from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db.session import get_db
from app.core.redis_client import get_redis

router = APIRouter()


@router.get("/health")
async def health_check(db: Session = Depends(get_db)):
    """Verifica que DB y Redis estén operativos."""
    # DB check
    db.execute(text("SELECT 1"))

    # Redis check
    r = get_redis()
    await r.ping()

    return {"status": "ok", "db": "up", "redis": "up"}
