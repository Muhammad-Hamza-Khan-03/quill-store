from typing import Generator
from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from redis.asyncio import Redis

from app.db.mongodb import get_database
from app.core.cache import get_redis
from app.crud.product_crud import CRUDProduct
from app.crud.category_crud import CRUDCategory
from app.crud.review_crud import CRUDReview
from app.models.product import Product
from app.models.category import Category
from app.models.review import Review
from app.services.product_service import ProductService
from app.services.cache_service import CacheService
from app.services.review_service import ReviewService

async def get_cache_service_dep(redis: Redis = Depends(get_redis)) -> CacheService:
    return CacheService(redis)

async def get_product_service(
    db: AsyncIOMotorDatabase = Depends(get_database),
    cache: CacheService = Depends(get_cache_service_dep)
) -> ProductService:
    product_crud = CRUDProduct(db["products"], Product)
    return ProductService(product_crud, cache)

async def get_review_service(
    db: AsyncIOMotorDatabase = Depends(get_database),
    cache: CacheService = Depends(get_cache_service_dep)
) -> ReviewService:
    review_crud = CRUDReview(db["product_reviews"], Review)
    product_crud = CRUDProduct(db["products"], Product)
    return ReviewService(review_crud, product_crud, cache)

async def get_category_crud(
    db: AsyncIOMotorDatabase = Depends(get_database)
) -> CRUDCategory:
    return CRUDCategory(db["categories"], Category)
