import json
import logging
import redis.asyncio as aioredis
from bot.config import REDIS_URL

logger = logging.getLogger(__name__)

_redis: aioredis.Redis | None = None

async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis

async def redis_get(key: str):
    r = await get_redis()
    val = await r.get(key)
    if val is None:
        return None
    try:
        return json.loads(val)
    except Exception:
        return val

async def redis_set(key: str, value, ttl: int = None):
    r = await get_redis()
    data = json.dumps(value) if not isinstance(value, str) else value
    if ttl:
        await r.setex(key, ttl, data)
    else:
        await r.set(key, data)

async def redis_delete(key: str):
    r = await get_redis()
    await r.delete(key)

async def redis_incr(key: str, ttl: int = None) -> int:
    r = await get_redis()
    val = await r.incr(key)
    if ttl and val == 1:
        await r.expire(key, ttl)
    return val

async def redis_get_int(key: str) -> int:
    val = await redis_get(key)
    try:
        return int(val) if val is not None else 0
    except Exception:
        return 0

async def check_cooldown(key: str, ttl: int) -> int:
    r = await get_redis()
    ttl_remaining = await r.ttl(key)
    if ttl_remaining > 0:
        return ttl_remaining
    await r.setex(key, ttl, "1")
    return 0

async def get_message_count(chat_id: int) -> int:
    return await redis_get_int(f"msg_count:{chat_id}")

async def increment_message_count(chat_id: int) -> int:
    return await redis_incr(f"msg_count:{chat_id}")

async def reset_message_count(chat_id: int):
    await redis_delete(f"msg_count:{chat_id}")

async def get_spawn_threshold(chat_id: int) -> int | None:
    val = await redis_get(f"spawn_threshold:{chat_id}")
    return int(val) if val else None

async def set_spawn_threshold(chat_id: int, threshold: int):
    await redis_set(f"spawn_threshold:{chat_id}", threshold)

async def get_active_spawn(chat_id: int) -> dict | None:
    return await redis_get(f"active_spawn:{chat_id}")

async def set_active_spawn(chat_id: int, data: dict):
    await redis_set(f"active_spawn:{chat_id}", data, ttl=3600)

async def clear_active_spawn(chat_id: int):
    await redis_delete(f"active_spawn:{chat_id}")

async def get_conversation_memory(user_id: int, chat_id: int) -> list:
    data = await redis_get(f"convo:{chat_id}:{user_id}")
    return data if isinstance(data, list) else []

async def update_conversation_memory(user_id: int, chat_id: int, role: str, text: str):
    key = f"convo:{chat_id}:{user_id}"
    history = await get_conversation_memory(user_id, chat_id)
    history.append({"role": role, "text": text})
    if len(history) > 10:
        history = history[-10:]
    await redis_set(key, history, ttl=3600)

async def get_chat_mood(chat_id: int) -> str:
    return await redis_get(f"mood:{chat_id}") or "neutral"

async def set_chat_mood(chat_id: int, mood: str):
    await redis_set(f"mood:{chat_id}", mood, ttl=3600)

async def get_gemini_usage(user_id: int) -> int:
    return await redis_get_int(f"gemini_usage:{user_id}")

async def increment_gemini_usage(user_id: int) -> int:
    return await redis_incr(f"gemini_usage:{user_id}", ttl=86400)

async def get_together_usage(user_id: int) -> int:
    return await redis_get_int(f"together_usage:{user_id}")

async def increment_together_usage(user_id: int) -> int:
    return await redis_incr(f"together_usage:{user_id}", ttl=86400)
