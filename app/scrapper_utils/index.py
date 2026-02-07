import asyncio
import logging
import random
import os
import csv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, Any, List

from crawl4ai import AsyncWebCrawler
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import PyMongoError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.models.product_scrapper_model import ProductShawl
from .scraper import (
    extract_product_links,
    extract_product_with_llm,
    extract_shopify_product_images,
    fetch_product_page_clean_html,
    get_browser_config,
    get_llm_strategy,
)

# ────────────────────────────────────────────────
# Logging setup
# ────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("shopify-scraper")

# ────────────────────────────────────────────────
# MongoDB Configuration
# ────────────────────────────────────────────────

MONGODB_URI = settings.SCRAPER_MONGODB_URL or settings.MONGODB_URL
DB_NAME = settings.SCRAPER_DB_NAME
COLLECTION_NAME = settings.SCRAPER_COLLECTION_NAME
CSV_PATH = os.path.join(os.path.dirname(__file__), "Product_data.csv")

if not MONGODB_URI:
    raise ValueError("MONGODB_URI is not set.")

client = AsyncIOMotorClient(MONGODB_URI)
db = client[DB_NAME]
collection = db[COLLECTION_NAME]

async def ensure_indexes():
    """Create unique index on url to prevent duplicates & speed up lookups"""
    try:
        await collection.create_index("url", unique=True)
        logger.info("Ensured unique index on 'url'")
    except PyMongoError as e:
        logger.warning(f"Index creation issue: {e}")

def get_existing_csv_urls() -> set:
    urls = set()
    if os.path.exists(CSV_PATH):
        try:
            with open(CSV_PATH, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get('url'):
                        urls.add(row['url'])
        except Exception as e:
            logger.error(f"Error reading CSV: {e}")
    return urls

def update_csv(product: Dict[str, Any]):
    file_exists = os.path.exists(CSV_PATH)
    fieldnames = ['url', 'title', 'description', 'image_urls', 'category', 'color', 'material', 'sizing', 'weight', 'origin', 'price']
    
    try:
        with open(CSV_PATH, mode='a', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            
            # Match CSV fields
            row = {
                'url': product.get('url'),
                'title': product.get('title'),
                'description': product.get('description'),
                'image_urls': "|".join(product.get('image_list', [])),
                'category': product.get('category'),
                'color': product.get('color'),
                'material': product.get('material'),
                'sizing': product.get('sizing'),
                'weight': product.get('weight'),
                'origin': product.get('origin'),
                'price': product.get('price')
            }
            writer.writerow(row)
    except Exception as e:
        logger.error(f"Error updating CSV: {e}")

def notify_admin(count: int, products: List[Dict[str, Any]]):
    if not settings.SMTP_HOST or not settings.SMTP_USER:
        logger.warning("SMTP not configured. Skipping notification.")
        return

    try:
        msg = MIMEMultipart()
        msg['From'] = settings.SMTP_USER
        msg['To'] = settings.ADMIN_EMAIL
        msg['Subject'] = f"Scraper Report: {count} New Products Found"

        body = f"Hello Admin,\n\nThe scraper has finished its task.\n\nTotal products fetched: {count}\n\n"
        body += "New products added:\n"
        for i, p in enumerate(products, 1):
            body += f"{i}. {p.get('title')} - {p.get('url')}\n"
        
        body += "\nAll data has been updated in the database and CSV file."
        msg.attach(MIMEText(body, 'plain'))

        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        logger.info(f"Notification sent to {settings.ADMIN_EMAIL}")
    except Exception as e:
        logger.error(f"Failed to send email notification: {e}")

def images_to_str(images: List[str]) -> str:
    return "|".join(images) if images else ""

# ────────────────────────────────────────────────
# Core product processing with retry
# ────────────────────────────────────────────────

@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=16),
    retry=retry_if_exception_type((Exception,)),
    before_sleep=lambda rs: logger.info(
        f"Retrying {rs.fn.__name__} after {rs.outcome.exception()!r} "
        f"(attempt {rs.attempt_number})"
    ),
    reraise=True,
)
async def process_single_product(
    crawler: AsyncWebCrawler,
    product_url: str,
    llm_strategy,
    session_id: str,
) -> Optional[Dict[str, Any]]:
    # ── Fetch clean HTML ───────────────────────────────────────
    page_data = await fetch_product_page_clean_html(
        crawler=crawler,
        product_url=product_url,
        session_id=session_id,
    )

    if not page_data or not page_data.get("html"):
        logger.warning(f"No content returned for {product_url}")
        return None

    source_url = page_data["source_url"]

    # ── Check if already fully processed ───────────────────────
    existing = await collection.find_one(
        {"url": source_url},
        projection={"title": 1, "description": 1, "_id": 0}
    )

    if existing and existing.get("title") and existing.get("description"):
        logger.info(f"[SKIP] Already in DB → {source_url}")
        return None

    # ── Extract images ─────────────────────────────────────────
    images = extract_shopify_product_images(
        html_content=page_data["html"],
        base_url=product_url,
        max_images=10,
    )

    if images:
        logger.info(f"[IMAGES] Found {len(images)} images → {product_url}")

    image_str = images_to_str(images)

    # ── LLM extraction ─────────────────────────────────────────
    product_dict = await extract_product_with_llm(
        llm_strategy=llm_strategy,
        sanitized_html=page_data["html"],
        image_links=images,
        source_url=source_url,
    )

    if not product_dict or not isinstance(product_dict, dict):
        logger.error(f"LLM returned invalid result for {source_url}")
        return None

    # Enrich with guaranteed fields
    product_dict["url"] = source_url
    if images:
        product_dict["image_urls"] = image_str   # string version
        product_dict["image_list"] = images      # list version

    # Keep only valid model fields + a few extras
    valid_fields = set(ProductShawl.model_fields.keys())
    valid_fields.update({"url", "image_urls", "image_list", "scraped_at"})

    filtered = {k: v for k, v in product_dict.items() if k in valid_fields}
    filtered["scraped_at"] = asyncio.get_event_loop().time()

    if not filtered.get("title"):
        logger.warning(f"Product without title: {source_url}")

    # ── Upsert to MongoDB ──────────────────────────────────────
    try:
        result = await collection.update_one(
            {"url": source_url},
            {"$set": filtered},
            upsert=True
        )

        if result.upserted_id:
            logger.info(f"[INSERT] New product → {filtered.get('title', '???')}  ({source_url})")
        else:
            logger.info(f"[UPDATE] Updated product → {filtered.get('title', '???')}  ({source_url})")
        
        # Also update CSV
        update_csv(filtered)

    except PyMongoError as e:
        logger.error(f"MongoDB error while saving {source_url}: {e}")
        return None

    return filtered

async def crawl_shopify_products():
    await ensure_indexes()
    
    existing_urls = get_existing_csv_urls()
    logger.info(f"Loaded {len(existing_urls)} existing URLs from CSV")

    browser_config = get_browser_config()
    llm_strategy = get_llm_strategy(
        llm_instructions=settings.SCRAPER_INSTRUCTIONS,
        output_format=ProductShawl,
    )

    session_id = "shopify_product_crawl_v3"
    visited = set()
    new_products = []

    async with AsyncWebCrawler(config=browser_config) as crawler:
        for page in range(1, settings.MAX_PAGES + 1):
            collection_url = settings.BASE_URL.format(page_number=page)
            logger.info(f"{'═' * 70}")
            logger.info(f"Processing collection page {page:2d} → {collection_url}")
            logger.info(f"{'═' * 70}")

            links = await extract_product_links(
                crawler=crawler,
                url=collection_url,
                session_id=session_id,
            )

            if not links:
                logger.info("No more product links found → stopping")
                break

            # Skip URLs that are already in CSV or visited this session
            new_links = [url for url in links if url not in visited and url not in existing_urls]
            visited.update(new_links)

            logger.info(f"Found {len(new_links)} new products to process on this page")

            for idx, url in enumerate(new_links, 1):
                logger.info(f"[{idx:2d}/{len(new_links)}] {url}")

                try:
                    result = await process_single_product(
                        crawler=crawler,
                        product_url=url,
                        llm_strategy=llm_strategy,
                        session_id=session_id,
                    )

                    if result:
                        new_products.append(result)
                        logger.info(f"✓ Total saved products this session: {len(new_products)}")

                except Exception as exc:
                    logger.exception(f"Critical failure processing {url}", exc_info=exc)

                await asyncio.sleep(random.uniform(3.2, 6.8))

            if page < settings.MAX_PAGES:
                await asyncio.sleep(random.uniform(4, 9))

    # Final summary and notification
    logger.info(f"Extraction finished. Total new successful products: {len(new_products)}")
    if new_products:
        notify_admin(len(new_products), new_products)
    
    llm_strategy.show_usage()

async def main():
    try:
        await crawl_shopify_products()
    except KeyboardInterrupt:
        logger.warning("Stopped by user (KeyboardInterrupt)")
    except Exception as e:
        logger.critical("Main loop crashed", exc_info=e)
    finally:
        client.close()
        logger.info("MongoDB connection closed")
