from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from app.api.api_v1.api import api_router
from app.core.config import settings
from app.db.mongodb import connect_to_mongo, close_mongo_connection, db
from app.core.cache import connect_to_redis, close_redis_connection
from app.crud.product_crud import CRUDProduct
from app.crud.category_crud import CRUDCategory
from app.crud.review_crud import CRUDReview
from app.models.product import Product
from app.models.category import Category
from app.models.review import Review

app = FastAPI(
    title=settings.PROJECT_NAME, openapi_url=f"{settings.API_V1_STR}/openapi.json"
)


@app.on_event("startup")
async def startup_event():
    await connect_to_mongo()
    await connect_to_redis()

    # Initialize indexes
    product_crud = CRUDProduct(db.db["products"], Product)
    category_crud = CRUDCategory(db.db["categories"], Category)
    review_crud = CRUDReview(db.db["product_reviews"], Review)

    await product_crud.create_indexes()
    await category_crud.create_indexes()
    await review_crud.create_indexes()
    print("Database indexes created")


@app.on_event("shutdown")
async def shutdown_event():
    await close_mongo_connection()
    await close_redis_connection()


# Middleware for request timing
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# CORS middleware - added after other middleware so it runs first
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS] or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Production-ready error handling
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback

    traceback.print_exc()
    # Log the exception here in production
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred.", "message": str(exc)},
    )


app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {"message": "Welcome to Quill Ecommerce API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    return {"status": "ok"}
