import json
from bs4 import BeautifulSoup
from pydantic import BaseModel
from typing import List, Set, Tuple
from crawl4ai import (
    AsyncWebCrawler,
    BrowserConfig,
    CacheMode,
    CrawlerRunConfig,
    LLMExtractionStrategy,
)

try:
    from crawl4ai import LLMConfig
except ImportError:
    from crawl4ai.extraction_strategy import LLMConfig

from app.core.config import settings
from urllib.parse import urljoin, urlparse
import re


def get_browser_config() -> BrowserConfig:
    """
    Returns the browser configuration for the crawler.

    Returns:
        BrowserConfig: The configuration settings for the browser.
    """
    # https://docs.crawl4ai.com/core/browser-crawler-config/
    return BrowserConfig(
        browser_type="chromium",  # Type of browser to simulate
        headless=True,  # Whether to run in headless mode (no GUI)
        verbose=True,  # Enable verbose logging
        # Add headers to appear more human-like
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        },
    )


def get_llm_strategy(
    llm_instructions: str, output_format: BaseModel
) -> LLMExtractionStrategy:
    """
    Returns the configuration for the language model extraction strategy.

    Returns:
        LLMExtractionStrategy: The settings for how to extract data using LLM.
    """
    # https://docs.crawl4ai.com/api/strategies/#llmextractionstrategy
    return LLMExtractionStrategy(
        llm_config=LLMConfig(
            provider=settings.LLM_MODEL,
            api_token=settings.OPENAI_API_KEY,
        ),
        schema=output_format.model_json_schema(),  # JSON schema of the data model
        extraction_type="schema",  # Type of extraction to perform
        instruction=llm_instructions,  # Instructions for the LLM
        input_format="markdown",  # Format of the input content
        verbose=True,  # Enable verbose logging
    )


ALLOWED_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def is_likely_product_image(src: str) -> bool:
    """Quick heuristic to filter obvious non-product images"""
    lower = src.lower()
    if any(
        x in lower
        for x in [
            "logo",
            "icon",
            "placeholder",
            "avatar",
            "badge",
            "payment",
            "social",
            "footer",
        ]
    ):
        return False
    if "cdn/shop/files/" in lower or "cdn/shop/products/" in lower:
        return True
    return any(lower.endswith(ext) for ext in ALLOWED_IMAGE_EXTENSIONS)


def sanitize_product_html(
    raw_html: str,
    base_url: str,
) -> Tuple[str, List[str]]:
    """
    Extract clean content + high-confidence product image URLs
    """
    soup = BeautifulSoup(raw_html, "html.parser")

    # Remove junk
    for tag in soup(
        [
            "script",
            "style",
            "noscript",
            "iframe",
            "svg",
            "nav",
            "footer",
            "header",
            "form",
        ]
    ):
        tag.decompose()

    # Try to find main product container
    selectors = [
        ".product__media-wrapper",
        ".product-single__media",
        ".product-media",
        ".swiper-container",
        "[data-product-single-media-wrapper]",
        ".shopify-section--product-media",
        "main",
        ".product",
        "#ProductSection",
        ".product__info-container + .product__media-wrapper",
    ]

    container = None
    for sel in selectors:
        container = soup.select_one(sel)
        if container:
            break

    if not container:
        container = soup.body  # fallback

    # ────────────────────────────────────────────────
    #   COLLECT IMAGE URLs – more aggressive & smarter
    # ────────────────────────────────────────────────
    image_urls: Set[str] = set()

    # 1. Classic <img> tags
    for img in container.find_all("img"):
        candidates = [
            img.get("src"),
            img.get("data-src"),
            img.get("data-lazy"),
            img.get("data-original"),
        ]
        for src in candidates:
            if not src:
                continue
            full = urljoin(base_url, src.split("?")[0].split("#")[0].strip())
            if is_likely_product_image(full):
                image_urls.add(full)

    # 2. srcset / data-srcset (very common on Shopify)
    for img in container.find_all(["img", "source"]):
        srcset = img.get("srcset") or img.get("data-srcset")
        if srcset:
            for part in srcset.split(","):
                url_part = part.strip().split(" ")[0]
                full = urljoin(base_url, url_part.split("?")[0].strip())
                if is_likely_product_image(full):
                    image_urls.add(full)

    # 3. Background images in style attributes (less common but happens)
    for el in container.find_all(style=True):
        style = el["style"]
        if "background-image" in style:
            start = style.find("url(")
            if start != -1:
                end = style.find(")", start)
                if end != -1:
                    url_str = style[start + 4 : end].strip("'\"")
                    full = urljoin(base_url, url_str.split("?")[0])
                    if is_likely_product_image(full):
                        image_urls.add(full)

    sorted_images = sorted(list(image_urls))

    # Clean container for text extraction (remove images if you want pure text)
    for img in container.find_all("img"):
        img.decompose()  # optional – depends if you want images in markdown or not

    cleaned_html = str(container)

    return cleaned_html, sorted_images


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def is_valid_shopify_product_url(url: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path.lower()

    # Must contain /products/
    if "/products/" not in path:
        return False

    # Reject CDN assets
    if path.startswith("/cdn/") or "/cdn/" in path:
        return False

    # Reject images
    if path.endswith(IMAGE_EXTENSIONS):
        return False

    return True


def normalize_shopify_product_url(url: str) -> str:
    parsed = urlparse(url)
    parts = parsed.path.split("/")

    # Find product handle
    if "products" in parts:
        idx = parts.index("products")
        handle = parts[idx + 1]
        return f"{parsed.scheme}://{parsed.netloc}/products/{handle}"

    return url


def extract_shopify_product_images(
    html_content: str,
    base_url: str,
    prefer_res: tuple = ("1800", "2000", "1500", "1200", "1080"),
    max_images: int = 10,
) -> List[str]:
    """
    More robust Shopify product image extractor — tries many selectors & patterns.
    Returns absolute URLs, prefers high-res variants.
    """
    soup = BeautifulSoup(html_content, "html.parser")
    images = set()

    base = base_url.rstrip("/") + "/"

    selectors = [
        # Classic photoswipe pattern
        "[data-photoswipe-src]",
        # Main slideshow images
        ".product__main-photos img.photoswipe__image",
        ".product-single__media img",
        "[data-product-single-media-wrapper] img",
        # Thumbnails pointing to high-res
        '.product__thumbs a[href*="_1800x"], .product__thumbs a[href*="x1800"]',
        "div[data-product-thumbs] a[href]",
        # Any media container
        "[data-product-images] img",
        ".product__media img",
        ".shopify-section--product-media img",
        "#ProductPhoto img, #ProductThumbs a",
    ]

    for sel in selectors:
        for elem in soup.select(sel):
            # 1. data-photoswipe-src (highest priority)
            if src := elem.get("data-photoswipe-src"):
                clean = urljoin(base, src.split("?")[0].split("#")[0])
                images.add(clean)

            # 2. <a> href in thumbs (very common)
            if elem.name == "a" and (href := elem.get("href")):
                if any(r in href for r in prefer_res) or re.search(r"_\d{3,4}x", href):
                    clean = urljoin(base, href.split("?")[0].split("#")[0])
                    images.add(clean)

            # 3. <img> src / srcset
            for img in [elem] if elem.name == "img" else elem.find_all("img"):
                candidates = [
                    img.get("src"),
                    img.get("data-src"),
                    img.get("data-photoswipe-src"),
                ]
                srcset = img.get("srcset") or img.get("data-srcset", "")
                if srcset:
                    for part in srcset.split(","):
                        u = part.strip().split(" ")[0]
                        if u.startswith("//"):
                            u = "https:" + u
                        candidates.append(u)

                for cand in [c for c in candidates if c]:
                    clean = urljoin(base, cand.split("?")[0].split("#")[0])
                    # Bonus: prefer higher res in filename
                    if any(res in clean for res in prefer_res) or re.search(
                        r"_\d{4}x", clean
                    ):
                        images.add(clean)
                    elif "cdn/shop/products/" in clean or "cdn/shop/files/" in clean:
                        images.add(clean)  # accept as fallback

    sorted_images = sorted(images)[:max_images]

    if not sorted_images:
        print("[IMG-WARNING] No images found — dumping partial HTML for debug:")
        # Debug helper: print first matching container if any
        for container_sel in [
            "[data-product-images]",
            ".product__photos",
            ".product__media",
            "main",
        ]:
            cont = soup.select_one(container_sel)
            if cont:
                print("   → Found container:", container_sel)
                print(str(cont)[:600] + "..." if len(str(cont)) > 600 else str(cont))
                break

    print(f"[IMG-EXTRACT] Found {len(sorted_images)} images for {base_url}")
    return sorted_images


async def extract_product_links(
    crawler: AsyncWebCrawler,
    url: str,
    session_id: str,
) -> set[str]:
    """
    Extract all valid product links from a collection page.

    Args:
        crawler: The web crawler instance
        url: Collection page URL
        session_id: Session identifier

    Returns:
        Set of normalized product URLs
    """
    try:
        result = await crawler.arun(
            url=url,
            config=CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                session_id=session_id,
                page_timeout=90000,  # 30 second timeout
            ),
        )

        if not result.success:
            print(f"[ERROR] Failed to fetch collection page: {result.error_message}")
            return set()

        if not result.cleaned_html:
            print("[WARNING] No HTML content returned from collection page")
            return set()

        soup = BeautifulSoup(result.cleaned_html, "html.parser")

        product_links = set()

        for a in soup.find_all("a", href=True):
            href = a["href"]
            full_url = urljoin(url, href)

            if is_valid_shopify_product_url(full_url):
                normalized_url = normalize_shopify_product_url(full_url)
                product_links.add(normalized_url)

        print(
            f"[INFO] Extracted {len(product_links)} product links from collection page"
        )
        return product_links

    except Exception as e:
        print(f"[ERROR] Exception while extracting product links: {e}")
        return set()


async def fetch_product_page_clean_html(
    crawler: AsyncWebCrawler, product_url: str, session_id: str
) -> dict | None:
    result = await crawler.arun(
        url=product_url,
        config=CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            session_id=session_id,
            page_timeout=60000,
            wait_until="networkidle",
            delay_before_return_html=2.5,
        ),
    )

    if not result.success or not result.cleaned_html:
        return None

    cleaned_html, images = sanitize_product_html(
        raw_html=result.html,
        base_url=product_url,
    )

    return {
        "html": cleaned_html,
        "images": images,  # now contains absolute URLs
        "source_url": product_url,
    }


async def fetch_product_page(
    crawler: AsyncWebCrawler,
    product_url: str,
    llm_strategy: LLMExtractionStrategy,
    session_id: str,
) -> dict | None:

    result = await crawler.arun(
        url=product_url,
        config=CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            extraction_strategy=llm_strategy,
            session_id=session_id,
        ),
    )

    if not (result.success and result.extracted_content):
        return None

    data = json.loads(result.extracted_content)

    if isinstance(data, list):
        return data[0]

    return data


async def extract_product_with_llm(
    llm_strategy: LLMExtractionStrategy,
    sanitized_html: str,
    image_links: list[str],
    source_url: str,
):
    """
    Extract product information using LLM from sanitized HTML.

    Args:
        llm_strategy: The LLM extraction strategy instance
        sanitized_html: Cleaned HTML content
        image_links: List of product image URLs
        source_url: Source URL of the product

    Returns:
        Extracted product data as dict or None if extraction fails
    """
    # Convert HTML to text for better LLM processing
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(sanitized_html, "html.parser")
    text_content = soup.get_text(separator="\n", strip=True)

    # Construct markdown-style content for the LLM
    markdown_content = f"""# Product Page

**URL:** {source_url}

## Product Information
{text_content}
"""

    try:
        # The LLMExtractionStrategy.run() expects:
        # - url: str
        # - sections: List[str] (list of markdown strings, NOT dicts!)
        sections = [
            markdown_content
        ]  # Just pass the markdown content as a list of strings

        # Call the run method (it's synchronous, not async!)
        result = llm_strategy.run(source_url, sections)

        if not result:
            return None

        # The result is already a list of dicts
        if isinstance(result, list) and len(result) > 0:
            return result[0]

        return result

    except Exception as e:
        print(f"[LLM ERROR] Extraction failed: {e}")
        import traceback

        traceback.print_exc()
        return None
