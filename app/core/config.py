import os
from typing import List, Optional, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Quill Ecommerce API"
    
    # MONGODB
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "quill_ecommerce"
    MONGODB_USERNAME: Optional[str] = None
    MONGODB_PASSWORD: Optional[str] = None
    
    # SCRAPER DB
    SCRAPER_MONGODB_URL: Optional[str] = None
    SCRAPER_DB_NAME: str = "shawl_scraper"
    SCRAPER_COLLECTION_NAME: str = "products"

    # REDIS
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_URL: Optional[str] = None
    
    # SMTP
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    ADMIN_EMAIL: str = "hamzakhan102003@gmail.com"

    # CLOUDINARY
    CLOUDINARY_CLOUD_NAME: Optional[str] = None
    CLOUDINARY_API_KEY: Optional[str] = None
    CLOUDINARY_API_SECRET: Optional[str] = None
    CLOUDINARY_UPLOAD_PRESET: Optional[str] = None
    CLOUDINARY_FOLDER: str = "quill"

    # X_ADMIN_KEY
    X_ADMIN_KEY: Optional[str] = None

    @field_validator("REDIS_URL", mode="before")
    @classmethod
    def assemble_redis_url(cls, v: Optional[str], info: dict) -> str:
        if isinstance(v, str):
            return v
        data = info.data
        return f"redis://{data.get('REDIS_HOST')}:{data.get('REDIS_PORT')}/{data.get('REDIS_DB')}"

    # BACKEND_CORS_ORIGINS is a JSON-formatted list of strings
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = []

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    SECRET_KEY: str = "supersecretkey"
    
    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=True, extra="ignore"
    )

    # Scraper settings
    LLM_MODEL: str = "gpt-4o-mini"
    OPENAI_API_KEY: Optional[str] = None
    
    BASE_URL: str = "https://scarvesaustralia.com.au/collections/pure-cashmere-shawls?page={page_number}"
    CSS_SELECTOR: str = "[class^='listing_right_section']"
    MAX_PAGES: int = 3
    
    SCRAPER_INSTRUCTIONS: str = (
        "Extract product information from the page. Rules: - title: exact product name - description: full descriptive marketing text - image_urls: all product image URLs (absolute) - category: 'shawl' or 'stole' only - color: primary color name - material, sizing, weight, origin: extract if explicitly stated - Do NOT infer values - Return an array of products"
    )

settings = Settings()
