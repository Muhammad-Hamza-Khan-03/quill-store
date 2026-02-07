from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.deps import get_review_service
from app.services.review_service import ReviewService
from app.models.review import Review, ReviewCreate

router = APIRouter()

@router.post("/", response_model=Review)
async def create_review(
    *,
    service: ReviewService = Depends(get_review_service),
    review_in: ReviewCreate
):
    return await service.create_review(review_in)

@router.get("/{product_id}", response_model=Dict[str, Any])
async def list_reviews(
    product_id: str,
    service: ReviewService = Depends(get_review_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    reviews, total = await service.list_reviews(product_id, skip=skip, limit=limit)
    return {
        "items": reviews,
        "total": total,
        "page": (skip // limit) + 1,
        "pages": (total + limit - 1) // limit
    }

@router.post("/{review_id}/vote")
async def vote_review(
    review_id: str,
    service: ReviewService = Depends(get_review_service)
):
    success = await service.vote_helpful(review_id)
    if not success:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"status": "success"}
