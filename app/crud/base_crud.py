from typing import Any, Dict, Generic, List, Optional, Type, TypeVar, Union
from bson import ObjectId
from pydantic import BaseModel
from motor.motor_asyncio import AsyncIOMotorCollection
from datetime import datetime

ModelType = TypeVar("ModelType", bound=BaseModel)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class CRUDBase(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    def __init__(self, collection: AsyncIOMotorCollection, model: Type[ModelType]):
        self.collection = collection
        self.model = model

    async def get(self, id: str) -> Optional[ModelType]:
        if not ObjectId.is_valid(id):
            return None
        doc = await self.collection.find_one({"_id": ObjectId(id)})
        return self.model(**doc) if doc else None

    async def get_multi(
        self, *, skip: int = 0, limit: int = 100, filter_query: Dict[str, Any] = {}
    ) -> List[ModelType]:
        cursor = self.collection.find(filter_query).skip(skip).limit(limit)
        results = await cursor.to_list(length=limit)
        return [self.model(**doc) for doc in results]

    async def create(self, *, obj_in: CreateSchemaType) -> ModelType:
        obj_in_data = obj_in.model_dump()
        obj_in_data["created_at"] = datetime.utcnow()
        obj_in_data["updated_at"] = datetime.utcnow()
        obj_in_data["is_deleted"] = False  # Ensure is_deleted is always set
        result = await self.collection.insert_one(obj_in_data)
        doc = await self.collection.find_one({"_id": result.inserted_id})
        return self.model(**doc)

    async def update(
        self, *, db_obj: ModelType, obj_in: Union[UpdateSchemaType, Dict[str, Any]]
    ) -> ModelType:
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.model_dump(exclude_unset=True)
        
        update_data["updated_at"] = datetime.utcnow()
        
        await self.collection.update_one(
            {"_id": ObjectId(db_obj.id)}, {"$set": update_data}
        )
        doc = await self.collection.find_one({"_id": ObjectId(db_obj.id)})
        return self.model(**doc)

    async def remove(self, *, id: str) -> bool:
        if not ObjectId.is_valid(id):
            return False
        result = await self.collection.delete_one({"_id": ObjectId(id)})
        return result.deleted_count > 0
