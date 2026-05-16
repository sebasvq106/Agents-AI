import json
import redis.asyncio as aioredis
from app.core.config import settings

_redis: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


# ── Helpers de contexto conversacional ───────────────────────────────────────

CONTEXT_TTL = 60 * 30  # 30 minutos


async def get_conversation(tenant_id: str, client_phone: str) -> dict:
    """Carga el contexto de una conversación desde Redis."""
    r = get_redis()
    key = f"conv:{tenant_id}:{client_phone}"
    data = await r.get(key)
    if data:
        return json.loads(data)
    return {"step": "start", "service": None, "messages": []}


async def save_conversation(tenant_id: str, client_phone: str, context: dict) -> None:
    """Guarda el contexto de una conversación en Redis con TTL de 30 min."""
    r = get_redis()
    key = f"conv:{tenant_id}:{client_phone}"
    await r.setex(key, CONTEXT_TTL, json.dumps(context))


async def clear_conversation(tenant_id: str, client_phone: str) -> None:
    """Limpia el contexto al finalizar una cita exitosamente."""
    r = get_redis()
    key = f"conv:{tenant_id}:{client_phone}"
    await r.delete(key)
