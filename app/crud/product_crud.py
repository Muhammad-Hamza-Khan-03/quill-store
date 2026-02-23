from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import OperationFailure
from app.crud.base_crud import CRUDBase
from app.models.product import Product, ProductCreate, ProductUpdate, ProductStatus

class CRUDProduct(CRUDBase[Product, ProductCreate, ProductUpdate]):
    async def get_by_slug(self, slug: str) -> Optional[Product]:
        doc = await self.collection.find_one({"slug": slug, "is_deleted": False})
        return self.model(**doc) if doc else None

    async def get_multi_with_filters(
        self,
        *,
        skip: int = 0,
        limit: int = 10,
        category_id: Optional[str] = None,
        gender: Optional[str] = None,
        product_type: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        color: Optional[str] = None,
        status: Optional[ProductStatus] = ProductStatus.ACTIVE,
        search_query: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: int = -1, # -1 for desc, 1 for asc
        include_inactive: bool = False
    ) -> Tuple[List[Product], int]:
        query: Dict[str, Any] = {"is_deleted": False}
        
        if not include_inactive:
            query["status"] = ProductStatus.ACTIVE
        elif status:
            query["status"] = status

        if category_id:
            query["category.id"] = category_id
        
        if gender:
            query["gender"] = gender
            
        if product_type:
            query["type"] = product_type
            
        if min_price is not None or max_price is not None:
            query["price.amount"] = {}
            if min_price is not None:
                query["price.amount"]["$gte"] = min_price
            if max_price is not None:
                query["price.amount"]["$lte"] = max_price
        
        if color:
            query["variations.color"] = {"$regex": f"^{color}$", "$options": "i"}

        if search_query:
            # Assumes a text index exists on name and description
            query["$text"] = {"$search": search_query}

        # Sorting logic
        sort_field = sort_by
        if sort_by == "price":
            sort_field = "price.amount"
        elif sort_by == "rating":
            sort_field = "rating.average"
            
        cursor = self.collection.find(query).sort(sort_field, sort_order).skip(skip).limit(limit)
        
        total_count = await self.collection.count_documents(query)
        results = await cursor.to_list(length=limit)
        
        return [self.model(**doc) for doc in results], total_count

    async def soft_delete(self, id: str) -> bool:
        if not ObjectId.is_valid(id):
            return False
        result = await self.collection.update_one(
            {"_id": ObjectId(id)}, 
            {"$set": {"is_deleted": True, "status": ProductStatus.ARCHIVED}}
        )
        return result.modified_count > 0

    async def update_rating(self, id: str, average: float, count: int) -> bool:
        if not ObjectId.is_valid(id):
            return False
        result = await self.collection.update_one(
            {"_id": ObjectId(id)},
            {"$set": {"rating.average": average, "rating.count": count}}
        )
        return result.modified_count > 0

    async def create_indexes(self):
        try:
            # Create text index for search
            await self.collection.create_index(
                [("name", "text"), ("description", "text"), ("material", "text")], 
                name="product_text_search"
            )
        except OperationFailure as e:
            # Code 85: IndexOptionsConflict, Code 86: IndexKeyConfigsConflict
            if e.code in (85, 86):
                await self.collection.drop_index("product_text_search")
                await self.collection.create_index(
                    [("name", "text"), ("description", "text"), ("material", "text")], 
                    name="product_text_search"
                )
            else:
                raise e
        except Exception as e:
            raise e
        
        # Create unique index for slug
        await self.collection.create_index("slug", unique=True)
        # Create index for price sorting
        await self.collection.create_index([("price.amount", 1)])
        # Create index for category filtering
        await self.collection.create_index("category.id")
        # Create index for status
        await self.collection.create_index("status")
