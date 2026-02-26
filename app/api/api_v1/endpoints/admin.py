import json
from typing import Any, Dict, List, Optional
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Body,
    Form,
    File,
    UploadFile,
    BackgroundTasks,
)
from pydantic import BaseModel
from app.api.deps import get_product_service, get_category_crud
from app.services.product_service import ProductService
from app.crud.category_crud import CRUDCategory
from app.models.product import Product, ProductCreate, ProductUpdate, ProductStatus
from app.models.category import Category, CategoryCreate, CategoryUpdate
from app.services.cloudinary_service import cloudinary_service

from app.api.admin_deps import get_current_admin
from app.scrapper_utils.index import main as run_scraper
from app.core.config import settings
from motor.motor_asyncio import AsyncIOMotorClient
import re

router = APIRouter()


class VerifyKeyRequest(BaseModel):
    key: str


class VerifyKeyResponse(BaseModel):
    valid: bool
    message: str


@router.post("/verify-key", response_model=VerifyKeyResponse)
async def verify_admin_key(request: VerifyKeyRequest):
    """
    Public endpoint to verify the admin access key.
    """
    if request.key == settings.X_ADMIN_KEY:
        return VerifyKeyResponse(valid=True, message="Valid admin key")
    return VerifyKeyResponse(valid=False, message="Invalid admin key")


# Scraper Management


@router.post("/scrape")
async def trigger_scraper(background_tasks: BackgroundTasks):
    """
    Trigger the product scraper. This is a long-running process and runs in the background.
    """
    background_tasks.add_task(run_scraper)
    return {"message": "Scraper started in the background"}


# Product Management


@router.post("/products", response_model=Product)
async def create_product(
    *,
    service: ProductService = Depends(get_product_service),
    product_data: str = Form(...),
    files: Optional[List[UploadFile]] = File(None),
    background_tasks: BackgroundTasks,
):
    try:
        data = json.loads(product_data)
        product_in = ProductCreate(**data)
    except Exception as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid product data format: {str(e)}"
        )

    # Create product
    import pymongo.errors

    try:
        product = await service.create_product(product_in)
    except pymongo.errors.DuplicateKeyError:
        raise HTTPException(
            status_code=400,
            detail="A product with this slug already exists. Please choose a different name.",
        )
    if files:
        image_tasks = []
        file_idx = 0
        for i, variation in enumerate(product_in.variations):
            # If variation doesn't have a URL and we have files left, use a file
            if not variation.image_url and file_idx < len(files):
                content = await files[file_idx].read()
                image_tasks.append((i, content))
                file_idx += 1

        if image_tasks:
            background_tasks.add_task(
                service.process_product_images, str(product.id), image_tasks
            )

    return product


@router.put("/products/{id}", response_model=Product)
async def update_product(
    *,
    id: str,
    service: ProductService = Depends(get_product_service),
    product_data: str = Form(...),
    files: Optional[List[UploadFile]] = File(None),
    background_tasks: BackgroundTasks,
):
    try:
        data = json.loads(product_data)
        product_in = ProductUpdate(**data)
    except Exception as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid product data format: {str(e)}"
        )

    product = await service.update_product(id, product_in)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Process background uploads if files are provided
    if files:
        image_tasks = []
        file_idx = 0
        # For updates, we need to match files to variations that were potentially updated/added
        # Logic: If a variation in the update data doesn't have an image_url but is being updated,
        # or if we want to replace an existing one.
        # Simpler logic for now: Match files to variations in the order they appear in the update data
        if product_in.variations:
            for i, variation in enumerate(product_in.variations):
                if not variation.image_url and file_idx < len(files):
                    content = await files[file_idx].read()
                    image_tasks.append((i, content))
                    file_idx += 1

            if image_tasks:
                background_tasks.add_task(
                    service.process_product_images, id, image_tasks
                )

    return product


@router.patch("/products/{id}/status", response_model=Product)
async def update_product_status(
    *,
    id: str,
    status: ProductStatus = Body(..., embed=True),
    service: ProductService = Depends(get_product_service),
):
    product = await service.update_product(id, ProductUpdate(status=status))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.delete("/products/{id}")
async def delete_product(
    *, id: str, service: ProductService = Depends(get_product_service)
):
    success = await service.delete_product(id)
    if not success:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"status": "success"}


@router.get("/products", response_model=Dict[str, Any])
async def list_products_admin(
    service: ProductService = Depends(get_product_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    status: Optional[ProductStatus] = None,
):
    products, total = await service.list_products(
        skip=skip, limit=limit, status=status, include_inactive=True
    )
    return {
        "items": products,
        "total": total,
        "page": (skip // limit) + 1,
        "pages": (total + limit - 1) // limit,
    }


# Category Management (Extra functionality for completeness)


@router.post("/categories", response_model=Category)
async def create_category(
    *,
    crud: CRUDCategory = Depends(get_category_crud),
    name: str = Form(...),
    slug: str = Form(...),
    description: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    category_in = CategoryCreate(name=name, slug=slug, description=description)

    if file:
        content = await file.read()
        upload_result = await cloudinary_service.upload_image(
            content, folder="quill/categories"
        )
        if upload_result:
            category_in.image_url = upload_result["url"]
            category_in.image_public_id = upload_result["public_id"]
        else:
            raise HTTPException(status_code=500, detail="Image upload failed")

    return await crud.create(obj_in=category_in)


@router.put("/categories/{category_id}", response_model=Category)
async def update_category(
    *,
    category_id: str,
    crud: CRUDCategory = Depends(get_category_crud),
    name: Optional[str] = Form(None),
    slug: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    category = await crud.get(id=category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    update_data = {}
    if name is not None:
        update_data["name"] = name
    if slug is not None:
        update_data["slug"] = slug
    if description is not None:
        update_data["description"] = description

    if file:
        # Delete old image if exists
        if category.image_public_id:
            await cloudinary_service.delete_image(category.image_public_id)

        content = await file.read()
        upload_result = await cloudinary_service.upload_image(
            content, folder="quill/categories"
        )
        if upload_result:
            update_data["image_url"] = upload_result["url"]
            update_data["image_public_id"] = upload_result["public_id"]
        else:
            raise HTTPException(status_code=500, detail="Image upload failed")

    category_update = CategoryUpdate(**update_data)
    return await crud.update(db_obj=category, obj_in=category_update)


@router.delete("/categories/{category_id}")
async def delete_category(
    *, category_id: str, crud: CRUDCategory = Depends(get_category_crud)
):
    category = await crud.get(id=category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    if category.image_public_id:
        await cloudinary_service.delete_image(category.image_public_id)

    await crud.remove(id=category_id)
    return {"status": "success", "message": "Category deleted"}


@router.get("/categories", response_model=List[Category])
async def list_categories(
    crud: CRUDCategory = Depends(get_category_crud), skip: int = 0, limit: int = 100
):
    return await crud.get_multi(skip=skip, limit=limit)


@router.get("/scraped-products")
async def get_scraped_products(
    category_crud: CRUDCategory = Depends(get_category_crud),
    product_service: ProductService = Depends(get_product_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """
    Fetch products from the shawl_scraper database and pre-fill them for the Quill Ecommerce schema.
    """
    scraper_client = AsyncIOMotorClient(
        settings.SCRAPER_MONGODB_URL or settings.MONGODB_URL
    )
    scraper_db = scraper_client[settings.SCRAPER_DB_NAME]
    scraper_collection = scraper_db[settings.SCRAPER_COLLECTION_NAME]

    cursor = scraper_collection.find().skip(skip).limit(limit)
    scraped_items = await cursor.to_list(length=limit)

    # Get total count for sequential item indexing fallback
    total_existing, _ = await product_service.list_products(limit=1)
    # We'll use the total count + index for sequential item_number
    # (In a real production app, we might want a more robust sequence)

    _, current_total = await product_service.list_products(
        limit=1, include_inactive=True
    )

    mapped_products = []

    for i, item in enumerate(scraped_items):
        # 1. Category Lookup
        category_name = item.get("category", "shawl")
        # Try to find category by name (case-insensitive)
        categories = await category_crud.get_multi(limit=100)
        category_obj = next(
            (c for c in categories if c.name.lower() == category_name.lower()), None
        )

        if not category_obj:
            # According to user request: return error message if category doesn't exist
            # But we are returning a list, so we'll just flag it or provide a descriptive error in the object
            category_data = {
                "error": f"Category '{category_name}' not found. Please create it first."
            }
        else:
            category_data = {"id": str(category_obj.id), "name": category_obj.name}

        # 2. Slug Generation (Simple AI-like slugify)
        title = item.get("title", "")
        slug = re.sub(r"[^a-zA-Z0-9]", "-", title.lower()).strip("-")
        slug = re.sub(r"-+", "-", slug)

        # 3. Variations (Multiple images, same color)
        image_list = item.get("image_list", [])
        if not image_list and item.get("image_urls"):
            image_list = item.get("image_urls", "").split("|")

        variations = []
        if image_list:
            # We put all images in one variation as per color requirement
            # Wait, the model Variation only has one image_url.
            # If we have multiple images, we might need multiple variations of the same color
            # or update the model. The user said: "Modify the image handling functionality that the
            # user can upload more than one pictures having same color"
            # Since our Variation model currently only has one image_url,
            # I will create multiple variations with the same color, or just list them.
            # Production standard: usually one variation per color.
            # I'll create one variation for EACH image but keep the same color.
            for img_url in image_list:
                variations.append(
                    {
                        "color": item.get("color", "Default Color"),
                        "image_url": img_url,
                        "public_id": None,
                    }
                )
        else:
            variations.append(
                {
                    "color": item.get("color", "Default Color"),
                    "image_url": None,
                    "public_id": None,
                }
            )

        # 4. Map to Quill Ecommerce Schema
        mapped_products.append(
            {
                "scraped_id": str(item.get("_id")),
                "name": title,
                "slug": slug,
                "gender": "female",  # Default as requested
                "category": category_data,
                "type": category_name,
                "item_number": current_total + skip + i + 1,  # Sequential
                "price": {"amount": float(item.get("price") or 0), "currency": "PKR"},
                "variations": variations,
                "description": item.get("description", ""),
                "material": item.get(
                    "material", "Pure Cashmere Wool"
                ),  # Fallback to sample if missing
                "sizing": item.get("sizing", "L 175cm W 33cm"),  # Fallback
                "weight": item.get("weight", "130gsm"),  # Fallback
                "status": "active",
                "origin": item.get("origin", "Pakistan"),
            }
        )

    total_scraped = await scraper_collection.count_documents({})
    scraper_client.close()
    return {
        "items": mapped_products,
        "count": len(mapped_products),
        "total_scraped": total_scraped,
    }
