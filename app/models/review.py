from typing import Optional
from pydantic import Field, validator, field_validator
from app.models.common import CoreModel, DateTimeModelMixin, PyObjectId

class ReviewBase(CoreModel):
    product_id: PyObjectId
    rating: int = Field(ge=1, le=5)
    text: str
    user_name: Optional[str] = "Anonymous"
    helpful_votes: int = 0

class ReviewCreate(ReviewBase):
    pass

class ReviewInDB(ReviewBase, DateTimeModelMixin):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)

class Review(ReviewInDB):
    pass
