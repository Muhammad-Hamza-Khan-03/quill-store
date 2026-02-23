from typing import List, Optional, Tuple
from app.crud.product_crud import CRUDProduct
from app.models.product import Product, ProductCreate, ProductUpdate
from app.services.cache_service import CacheService


class ProductService:
    def __init__(self, product_crud: CRUDProduct, cache_service: CacheService):
        self.crud = product_crud
        self.cache = cache_service

    async def get_product(self, slug_or_id: str) -> Optional[Product]:
        # Try cache first
        cache_key = self.cache.generate_product_key(slug_or_id)
        cached_product = await self.cache.get(cache_key)
        if cached_product:
            return Product(**cached_product)

        # Try ID
        product = await self.crud.get(slug_or_id)
        if not product:
            # Try slug
            product = await self.crud.get_by_slug(slug_or_id)

        if product:
            await self.cache.set(cache_key, product.model_dump(mode="json"), ttl=1800)
            # Cache by slug too if we used ID
            if product.slug != slug_or_id:
                await self.cache.set(
                    self.cache.generate_product_key(product.slug),
                    product.model_dump(mode="json"),
                    ttl=1800,
                )

        return product

    async def list_products(self, **filters) -> Tuple[List[Product], int]:
        cache_key = self.cache.generate_list_key("products", filters)
        cached_data = await self.cache.get(cache_key)

        if cached_data:
            products = [Product(**p) for p in cached_data["products"]]
            return products, cached_data["count"]

        products, total_count = await self.crud.get_multi_with_filters(**filters)

        # Cache list
        await self.cache.set(
            cache_key,
            {
                "products": [p.model_dump(mode="json") for p in products],
                "count": total_count,
            },
            ttl=300,  # Shorter TTL for lists
        )

        return products, total_count

    async def create_product(self, product_in: ProductCreate) -> Product:
        product = await self.crud.create(obj_in=product_in)
        # Invalidate list caches
        await self.cache.delete_by_pattern("products:list:*")
        return product

    async def update_product(
        self, id: str, product_in: ProductUpdate
    ) -> Optional[Product]:
        db_obj = await self.crud.get(id)
        if not db_obj:
            return None

        updated_product = await self.crud.update(db_obj=db_obj, obj_in=product_in)

        # Invalidate caches
        await self.cache.delete(self.cache.generate_product_key(id))
        await self.cache.delete(self.cache.generate_product_key(updated_product.slug))
        await self.cache.delete_by_pattern("products:list:*")

        return updated_product

    async def delete_product(self, id: str) -> bool:
        product = await self.crud.get(id)
        if not product:
            return False

        success = await self.crud.soft_delete(id)
        if success:
            await self.cache.delete(self.cache.generate_product_key(id))
            await self.cache.delete(self.cache.generate_product_key(product.slug))
            await self.cache.delete_by_pattern("products:list:*")
        return success

    async def process_product_images(
        self, product_id: str, image_tasks: List[Tuple[int, bytes]]
    ):
        from app.services.cloudinary_service import cloudinary_service

        product = await self.crud.get(product_id)
        if not product:
            return

        variations = [v.model_dump() for v in product.variations]
        updated = False

        for index, content in image_tasks:
            if index < len(variations):
                # Delete old image if it exists
                old_public_id = variations[index].get("public_id")
                if old_public_id:
                    await cloudinary_service.delete_image(old_public_id)

                # Upload new image
                upload_result = await cloudinary_service.upload_image(content)
                if upload_result:
                    variations[index]["image_url"] = upload_result["url"]
                    variations[index]["public_id"] = upload_result["public_id"]
                    updated = True

        if updated:
            await self.crud.update(db_obj=product, obj_in={"variations": variations})
            # Invalidate cache
            await self.cache.delete(self.cache.generate_product_key(product_id))
            await self.cache.delete(self.cache.generate_product_key(product.slug))
            await self.cache.delete_by_pattern("products:list:*")
