import logging
import redis
import os
import json
from typing import Optional, Any

logger = logging.getLogger(__name__)


def report_cache_key(owner_id: int, ticker: str) -> str:
    # One saved analysis per owner and ticker, even after a currency change.
    return f"report:v2:{owner_id}:{ticker}"


# Initialize Redis Connection
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

r = None
try:
    r = redis.from_url(REDIS_URL, decode_responses=True)
    # Fast ping to check connection
    r.ping()
    print("✅ Redis Connected")
except redis.RedisError:
    print("⚠️ Warning: Redis not connected. Caching disabled.")
    if r is not None:
        r.close()
    r = None

class CacheService:
    @staticmethod
    def close() -> None:
        if r is not None:
            r.close()

    @staticmethod
    def get(key: str) -> Optional[Any]:
        if not r: return None
        try:
            data = r.get(key)
            return json.loads(data) if data else None
        except (redis.RedisError, ValueError):
            logger.warning("Cache read failed")
            return None

    @staticmethod
    def set(key: str, value: Any, expire_seconds: int = 3600):
        if not r: return
        try:
            r.setex(key, expire_seconds, json.dumps(value))
        except redis.RedisError:
            logger.warning("Cache write failed")

    @staticmethod
    def delete(*keys: str) -> None:
        if not r or not keys:
            return
        try:
            r.delete(*keys)
        except redis.RedisError:
            logger.warning("Cache invalidation failed")
