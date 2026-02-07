from motor.motor_asyncio import AsyncIOMotorCollection
from app.crud.base_crud import CRUDBase
from app.models.category import Category, CategoryCreate, CategoryUpdate

class CRUDCategory(CRUDBase[Category, CategoryCreate, CategoryUpdate]):
    async def get_by_slug(self, slug: str) -> Category:
        doc = await self.collection.find_one({"slug": slug})
        return self.model(**doc) if doc else None
    
    async def create_indexes(self):
        await self.collection.create_index("slug", unique=True)
