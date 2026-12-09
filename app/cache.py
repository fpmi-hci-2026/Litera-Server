"""Optional Redis cache wrapper with graceful in-memory fallback."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional, Tuple

import redis

from app.config import get_settings

logger = logging.getLogger("litera.cache")


class CacheService:
    """Caches JSON payloads in Redis with automatic fallback when Redis is unavailable."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        settings = get_settings()
        self.redis_url = redis_url or settings.redis_url
        self._client: Optional[redis.Redis] = None
        self._memory_store: Dict[str, Tuple[float, str]] = {}
        self._redis_available: Optional[bool] = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            client = redis.Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
            client.ping()
            self._client = client
            self._redis_available = True
        except Exception as exc:
            logger.info("Redis unavailable (%s); using in-memory fallback cache.", exc)
            self._client = None
            self._redis_available = False

    def ping(self) -> str:
        """Return cache backend status string."""
        if self._client is not None:
            try:
                self._client.ping()
                return "connected"
            except Exception:
                self._redis_available = False
                self._client = None
        return "fallback_memory"

    def get_json(self, key: str) -> Optional[Any]:
        """Retrieve a JSON-decoded cached value."""
        if self._client is not None:
            try:
                raw = self._client.get(key)
                return json.loads(raw) if raw is not None else None
            except Exception:
                pass

        entry = self._memory_store.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if expires_at < time.time():
            self._memory_store.pop(key, None)
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        """Store a JSON-serializable value with TTL."""
        raw = json.dumps(value, default=str)
        if self._client is not None:
            try:
                self._client.setex(key, ttl_seconds, raw)
                return
            except Exception:
                pass
        self._memory_store[key] = (time.time() + ttl_seconds, raw)

    def delete_prefix(self, prefix: str) -> None:
        """Invalidate all keys starting with prefix."""
        if self._client is not None:
            try:
                keys = list(self._client.scan_iter(match=f"{prefix}*"))
                if keys:
                    self._client.delete(*keys)
            except Exception:
                pass
        for key in list(self._memory_store.keys()):
            if key.startswith(prefix):
                self._memory_store.pop(key, None)


cache_service = CacheService()
