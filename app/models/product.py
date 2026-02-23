from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import Field
from app.models.common import CoreModel, DateTimeModelMixin, PyObjectId

class ProductStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"

class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    UNISEX = "unisex"

class Price(CoreModel):
    amount: float
    currency: str = "PKR"

class Variation(CoreModel):
    color: str
    image_url: Optional[str] = None
    public_id: Optional[str] = None

class ProductCategory(CoreModel):
    id: PyObjectId
    name: str

class ProductRating(CoreModel):
    average: float = 0.0
    count: int = 0

class ProductBase(CoreModel):
    name: str
    slug: str
    gender: Gender
    category: ProductCategory
    type: str # e.g., "shawl"
    item_number: int
    price: Price
    variations: List[Variation]
    description: str
    material: Optional[str] = None
    sizing: Optional[str] = None
    weight: Optional[str] = None
    status: ProductStatus = ProductStatus.DRAFT

class ProductCreate(ProductBase):
    pass

class ProductUpdate(CoreModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    gender: Optional[Gender] = None
    category: Optional[ProductCategory] = None
    type: Optional[str] = None
    item_number: Optional[int] = None
    price: Optional[Price] = None
    variations: Optional[List[Variation]] = None
    description: Optional[str] = None
    material: Optional[str] = None
    sizing: Optional[str] = None
    weight: Optional[str] = None
    status: Optional[ProductStatus] = None

class ProductInDB(ProductBase, DateTimeModelMixin):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    rating: ProductRating = Field(default_factory=ProductRating)
    is_deleted: bool = False

class Product(ProductInDB):
    pass
