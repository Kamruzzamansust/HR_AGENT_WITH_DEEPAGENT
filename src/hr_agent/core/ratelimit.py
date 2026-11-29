import logging
import time

from fastapi import HTTPException
from redis.exceptions import RedisError

from hr_agent.core.config import settings

log = logging.getLogger(__name__)


async def check(redis, user_id: str) -> None:
    """Fixed-window per-user limits (per minute and per day). Raises 429 with Retry-After.
    shortcut: fails open if Redis is down (logged); fixed windows allow short bursts at window edges."""
    if redis is None:
        return
    now = int(time.time())
    mk, dk = f"rl:m:{user_id}:{now // 60}", f"rl:d:{user_id}:{now // 86400}"
    try:
        pipe = redis.pipeline()
        pipe.incr(mk)
        pipe.expire(mk, 90)
        pipe.incr(dk)
        pipe.expire(dk, 90000)
        per_min, _, per_day, _ = await pipe.execute()
    except RedisError:
        log.warning("rate limiter unavailable; allowing request", exc_info=True)
        return
    if per_min > settings.RATE_LIMIT_PER_MIN:
        raise HTTPException(429, "Too many requests, slow down", headers={"Retry-After": str(60 - now % 60)})
    if per_day > settings.RATE_LIMIT_PER_DAY:
        raise HTTPException(429, "Daily request limit reached", headers={"Retry-After": str(86400 - now % 86400)})
