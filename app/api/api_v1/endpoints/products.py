from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.deps import get_product_service
from app.services.product_service import ProductService
from app.models.product import Product, ProductStatus

router = APIRouter()

@router.get("/", response_model=Dict[str, Any])
async def list_products(
    service: ProductService = Depends(get_product_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    category_id: Optional[str] = None,
    gender: Optional[str] = None,
    type: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    color: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = Query("created_at", pattern="^(created_at|price|rating)$"),
    sort_order: int = Query(-1, ge=-1, le=1)
):
    products, total = await service.list_products(
        skip=skip,
        limit=limit,
        category_id=category_id,
        gender=gender,
        product_type=type,
        min_price=min_price,
        max_price=max_price,
        color=color,
        search_query=search,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return {
        "items": products,
        "total": total,
        "page": (skip // limit) + 1,
        "pages": (total + limit - 1) // limit
    }

@router.get("/{slug_or_id}", response_model=Product)
async def get_product(
    slug_or_id: str,
    service: ProductService = Depends(get_product_service)
):
    product = await service.get_product(slug_or_id)
    if not product or product.status != ProductStatus.ACTIVE or product.is_deleted:
        raise HTTPException(status_code=404, detail="Product not found")
    return product
