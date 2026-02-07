import redis.asyncio as redis
from app.core.config import settings

class Cache:
    redis_client: redis.Redis = None

cache = Cache()

async def get_redis():
    return cache.redis_client

async def connect_to_redis():
    cache.redis_client = redis.from_url(
        settings.REDIS_URL, 
        encoding="utf-8", 
        decode_responses=True
    )
    print("Connected to Redis")

async def close_redis_connection():
    if cache.redis_client:
        await cache.redis_client.close()
    print("Closed Redis connection")
