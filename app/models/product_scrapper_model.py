from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List, Literal


class ProductShawl(BaseModel):
    """
    Structured representation of a luxury shawl / stole product page.
    """

    url: str = Field(
        ...,
        description="Product page URL"
    )

    title: str = Field(
        ...,
        description="Primary product title or name of the shawl"
    )

    description: str = Field(
        ...,
        description="Full marketing and product description text"
    )

    image_urls: List[HttpUrl] = Field(
        default_factory=list,
        description="List of absolute image URLs associated with the product"
    )

    category: Literal["shawl", "stole"] = Field(
        ...,
        description="Product category classification"
    )

    color: Optional[str] = Field(
        None,
        description="Primary color of the product (e.g., Pearl White, Off White)"
    )

    material: Optional[str] = Field(
        None,
        description="Material composition (e.g., 100% Pure Cashmere)"
    )

    sizing: Optional[str] = Field(
        None,
        description="Size dimensions of the product (e.g., L 230cm, W 73cm)"
    )

    weight: Optional[str] = Field(
        None,
        description="Weight or fabric density (e.g., 140gsm)"
    )

    origin: Optional[str] = Field(
        None,
        description="Country of origin or manufacturing location"
    )
    price: Optional[float] = Field(
        None,
        description="Retail price of the product in AUD"
    )