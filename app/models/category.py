from typing import Optional
from pydantic import Field
from app.models.common import CoreModel, DateTimeModelMixin, PyObjectId


class CategoryBase(CoreModel):
    name: str
    slug: str
    description: Optional[str] = None
    image_url: Optional[str] = None
    image_public_id: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(CoreModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    image_public_id: Optional[str] = None


class CategoryInDB(CategoryBase, DateTimeModelMixin):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)


class Category(CategoryInDB):
    pass
