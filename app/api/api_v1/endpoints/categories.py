from typing import Any, List
from fastapi import APIRouter, Depends
from app.api.deps import get_category_crud
from app.crud.category_crud import CRUDCategory
from app.models.category import Category

router = APIRouter()

@router.get("/", response_model=List[Category])
async def list_categories(
    crud: CRUDCategory = Depends(get_category_crud),
    skip: int = 0,
    limit: int = 100
):
    return await crud.get_multi(skip=skip, limit=limit)

@router.get("/{slug}", response_model=Category)
async def get_category_by_slug(
    slug: str,
    crud: CRUDCategory = Depends(get_category_crud)
):
    return await crud.get_by_slug(slug)
