from typing import List, Tuple
from bson import ObjectId
from app.crud.base_crud import CRUDBase
from app.models.review import Review, ReviewCreate


class CRUDReview(
    CRUDBase[Review, ReviewCreate, ReviewCreate]
):  # Using Create for Update as we don't allow edits
    async def get_by_product(
        self, product_id: str, skip: int = 0, limit: int = 20
    ) -> Tuple[List[Review], int]:
        query = {"product_id": product_id}
        cursor = (
            self.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
        )
        results = await cursor.to_list(length=limit)
        total_count = await self.collection.count_documents(query)
        return [self.model(**doc) for doc in results], total_count

    async def get_average_rating(self, product_id: str) -> Tuple[float, int]:
        pipeline = [
            {"$match": {"product_id": product_id}},
            {
                "$group": {
                    "_id": "$product_id",
                    "average_rating": {"$avg": "$rating"},
                    "count": {"$sum": 1},
                }
            },
        ]
        cursor = self.collection.aggregate(pipeline)
        result = await cursor.to_list(length=1)
        if result:
            return round(result[0]["average_rating"], 1), result[0]["count"]
        return 0.0, 0

    async def add_helpful_vote(self, review_id: str) -> bool:
        if not ObjectId.is_valid(review_id):
            return False
        result = await self.collection.update_one(
            {"_id": ObjectId(review_id)}, {"$inc": {"helpful_votes": 1}}
        )
        return result.modified_count > 0

    async def create_indexes(self):
        await self.collection.create_index("product_id")
        await self.collection.create_index("created_at")
