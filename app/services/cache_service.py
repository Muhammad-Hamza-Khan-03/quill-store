import json
from datetime import datetime
from typing import Any, Optional
from redis.asyncio import Redis
from app.core.cache import cache
from app.core.config import settings

class CacheService:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    async def get(self, key: str) -> Optional[Any]:
        data = await self.redis.get(key)
        return json.loads(data) if data else None

    async def set(self, key: str, value: Any, ttl: int = 3600):
        def custom_serializer(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")
            
        await self.redis.set(key, json.dumps(value, default=custom_serializer), ex=ttl)

    async def delete(self, key: str):
        await self.redis.delete(key)

    async def delete_by_pattern(self, pattern: str):
        keys = await self.redis.keys(pattern)
        if keys:
            await self.redis.delete(*keys)

    @staticmethod
    def generate_product_key(slug_or_id: str) -> str:
        return f"product:{slug_or_id}"

    @staticmethod
    def generate_list_key(prefix: str, params: dict) -> str:
        # Create a deterministic key from parameters
        sorted_params = sorted(params.items())
        params_str = ":".join([f"{k}={v}" for k, v in sorted_params if v is not None])
        return f"{prefix}:list:{params_str}"

def get_cache_service():
    return CacheService(cache.redis_client)
