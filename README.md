# Quill Store API: FastAPI + MongoDB + Redis E-commerce Backend with an LLM Product Scraper

Quill Store is the backend for Quill, a three-part e-commerce experiment for a pashmina shawl shop. It is a FastAPI REST API over MongoDB (Motor, async) with a Redis cache, Cloudinary image uploads and an admin product scraper. The scraper crawls Shopify collection pages with Crawl4AI and Playwright, extracts product fields with an OpenAI model, and stores the results in a separate MongoDB database. An admin then pulls the scraped products into the catalogue.

**Topics:** FastAPI, Python 3.11, MongoDB, Motor, async Python, Redis caching, Pydantic v2, pydantic-settings, REST API, Cloudinary, web scraping, Crawl4AI, Playwright, LLM data extraction, OpenAI gpt-4o-mini, Shopify scraping, tenacity retries, Docker Compose, e-commerce backend, product catalogue API.

The Quill project has three repositories:

| Repo | Role |
|---|---|
| [quill-web](https://github.com/Muhammad-Hamza-Khan-03/quill-web) | Customer storefront (Next.js 14) |
| [quill-panel](https://github.com/Muhammad-Hamza-Khan-03/quill-panel) | Admin panel (Next.js 16) |
| **quill-store** (this repo) | REST API, cache and scraper |

## What it does

- **Catalogue API.** Products and categories with pagination, category filter, text search and sorting by date, price or rating. Lookup by slug or ID.
- **Reviews.** Customers post reviews and vote on them.
- **Admin API.** Create, update, change status and delete products and categories; trigger the scraper; list scraped products pre-filled for the catalogue schema.
- **Image uploads.** Upload and delete product images on Cloudinary.
- **Caching.** Product pages are cached in Redis for 30 minutes and product lists for 5 minutes. Writes clear the list cache.
- **Scraper.** Crawls numbered collection pages, collects product links, extracts product data with an LLM and saves it to MongoDB with a unique index on URL. It emails a summary over SMTP when configured.

## Architecture

```mermaid
flowchart LR
    W[quill-web<br/>storefront] -->|GET products,<br/>categories, reviews| API[FastAPI<br/>/api/v1]
    P[quill-panel<br/>admin] -->|admin routes,<br/>image upload| API
    API --> C[(Redis cache)]
    API --> M[(MongoDB<br/>quill_ecommerce)]
    API --> CL[Cloudinary]
    API -->|POST /admin/scrape<br/>background task| S[Scraper]
    S --> CR[Crawl4AI + Playwright<br/>Shopify pages]
    CR --> LLM[OpenAI gpt-4o-mini<br/>field extraction]
    LLM --> SM[(MongoDB<br/>shawl_scraper)]
    S -.summary.-> E[SMTP email]
    SM -->|GET /admin/scraped-products| API
```

The scraped data lives in its own database. Nothing reaches the catalogue until an admin saves it through the product routes.

## API

All routes are under `/api/v1`. OpenAPI JSON is at `/api/v1/openapi.json`; Swagger UI at `/docs`.

| Method and path | Purpose |
|---|---|
| `GET /products/` | List products (`skip`, `limit`, `category_id`, `search`, `sort_by`, `sort_order`) |
| `GET /products/{slug_or_id}` | One product |
| `GET /categories/`, `GET /categories/{slug}` | Categories |
| `POST /reviews/`, `GET /reviews/{product_id}`, `POST /reviews/{review_id}/vote` | Reviews |
| `POST /admin/verify-key` | Check an admin key (returns `valid: true/false`) |
| `POST /admin/scrape` | Start the scraper in the background |
| `GET/POST /admin/products`, `PUT/DELETE /admin/products/{id}`, `PATCH /admin/products/{id}/status` | Product management |
| `GET/POST /admin/categories`, `PUT/DELETE /admin/categories/{id}` | Category management |
| `GET /admin/scraped-products` | Scraped items mapped to the catalogue schema |
| `POST /uploads/image`, `DELETE /uploads/image` | Cloudinary upload and delete (needs `X-Admin-Key`) |
| `GET /health` | Liveness |

## Tech stack

| Layer | Tools |
|---|---|
| API | FastAPI, Uvicorn, Pydantic v2, pydantic-settings |
| Database | MongoDB with Motor (async driver), indexes created on startup |
| Cache | Redis (`redis.asyncio`) |
| Media | Cloudinary |
| Scraper | Crawl4AI, Playwright (Chromium), OpenAI, tenacity, smtplib |
| Packaging | Docker, Docker Compose |

## How it works

- **Layers.** `endpoints/` (HTTP) call `services/` (cache logic), which call `crud/` (MongoDB). A shared `base_crud.py` holds the common create, read, update and delete code.
- **Cache-aside.** `ProductService` reads Redis first, falls back to MongoDB and writes the result back with a TTL. Any product write deletes keys matching `products:list:*`.
- **LLM extraction with strict rules.** The prompt (`SCRAPER_INSTRUCTIONS` in `app/core/config.py`) tells the model to return only fields stated on the page and not to guess. Images are taken from the HTML directly, not from the model.
- **Duplicate-safe scraping.** A unique index on `url` stops the same product being saved twice across runs.

## Run locally

Requirements: Python 3.11, MongoDB, Redis (or Docker).

```bash
git clone https://github.com/Muhammad-Hamza-Khan-03/quill-store.git
cd quill-store
```

Create `.env` (there is no example file yet):

```bash
MONGODB_URL=mongodb://localhost:27017
ADMIN_EMAIL=you@example.com          # required by the settings class
X_ADMIN_KEY=change-me
BACKEND_CORS_ORIGINS=http://localhost:5000,http://localhost:3000
# optional: CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET
# optional scraper: OPENAI_API_KEY, BASE_URL (with {page_number}), SCRAPER_MONGODB_URL, SMTP_*
```

With Docker (API and Redis; point `MONGODB_URL` at your MongoDB):

```bash
docker compose up --build
```

Without Docker:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000/docs`.

## Known issues

These are worth fixing before any real deployment, and are common mistakes in FastAPI admin APIs:

- **Admin routes are not protected.** Only `/uploads/image` checks `X-Admin-Key`. The `/admin/...` product, category and scraper routes have no auth dependency. Fix: `APIRouter(dependencies=[Depends(get_current_admin)])` in `endpoints/admin.py`, keeping `/verify-key` on a separate router.
- **Key comparison.** `get_current_admin` uses `!=`. Use `secrets.compare_digest` and refuse all requests when `X_ADMIN_KEY` is unset (today an unset key plus a missing header compares `None == None`).
- **Error details leak.** The global exception handler returns `str(exc)` to the client.
- **CORS.** An empty `BACKEND_CORS_ORIGINS` falls back to `*` together with `allow_credentials=True`.
- **Default secret.** `SECRET_KEY` defaults to `"supersecretkey"`.
- **Scraper import side effect.** `scrapper_utils/index.py` opens a MongoDB client at import time.
- No tests and no `.env.example` yet.

## Project layout

```text
app/
  main.py                 App, startup (MongoDB, Redis, indexes), CORS, error handler
  api/api_v1/endpoints/   products, categories, reviews, admin, uploads
  services/               product_service (cache-aside), cache_service, review_service, cloudinary_service
  crud/                   MongoDB access (base_crud + per collection)
  models/                 Pydantic models
  scrapper_utils/         Crawl4AI + LLM scraper (index.py is the entry point)
  core/                   settings, Redis client
  db/mongodb.py           Motor client
Dockerfile, docker-compose.yml
```

## What this project shows

- Backend API development with FastAPI, async MongoDB (Motor) and Pydantic.
- Caching with Redis using the cache-aside pattern and TTL-based invalidation.
- Web scraping with headless browsers and LLM-based structured data extraction.
- Third-party integrations: Cloudinary media, SMTP email.
- Containerised local setup with Docker Compose.

## Author

Muhammad Hamza Khan, Full-Stack AI Engineer, Lahore, Pakistan · [Portfolio](https://muhammadhamzakhan.vercel.app/) · [LinkedIn](https://www.linkedin.com/in/muhammadhamzakhan/) · [GitHub](https://github.com/Muhammad-Hamza-Khan-03)
