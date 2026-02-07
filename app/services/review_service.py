from motor.motor_asyncio import AsyncIOMotorCollection
from app.crud.review_crud import CRUDReview
from app.crud.product_crud import CRUDProduct
from app.models.review import Review, ReviewCreate
from app.services.cache_service import CacheService

class ReviewService:
    def __init__(self, review_crud: CRUDReview, product_crud: CRUDProduct, cache_service: CacheService):
        self.review_crud = review_crud
        self.product_crud = product_crud
        self.cache = cache_service

    async def create_review(self, review_in: ReviewCreate) -> Review:
        # Create the review
        review = await self.review_crud.create(obj_in=review_in)
        
        # Recalculate and update product rating
        avg_rating, count = await self.review_crud.get_average_rating(review.product_id)
        await self.product_crud.update_rating(review.product_id, avg_rating, count)
        
        # Invalidate product cache
        product = await self.product_crud.get(review.product_id)
        if product:
            await self.cache.delete(self.cache.generate_product_key(review.product_id))
            await self.cache.delete(self.cache.generate_product_key(product.slug))
            # Also invalidate lists as rating might be a sort criteria
            await self.cache.delete_by_pattern("products:list:*")
            
        return review

    async def list_reviews(self, product_id: str, skip: int = 0, limit: int = 20):
        return await self.review_crud.get_by_product(product_id, skip, limit)

    async def vote_helpful(self, review_id: str) -> bool:
        return await self.review_crud.add_helpful_vote(review_id)
