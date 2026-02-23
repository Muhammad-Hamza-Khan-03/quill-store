---
description: 
---

# API Documentation - CURL Commands

## Public Products API

### List Products
```bash
curl -X GET "http://localhost:8000/api/v1/products/?skip=0&limit=10" \
     -H "accept: application/json"
```
**Sample Response:**
```json
{
  "items": [
    {
      "name": "Pashmina shawl",
      "slug": "pashmina-premium-shawl",
      "gender": "male",
      "category": {
        "id": "675c9f8e8b5e4f001234abcd",
        "name": "shawl"
      },
      "type": "shawl",
      "item_number": 1,
      "price": {
        "amount": 1920.0,
        "currency": "PKR"
      },
      "variations": [
        {
          "color": "black",
          "image_url": "https://res.cloudinary.com/dpirlrwv0/image/upload/v1/quill/abc.jpg",
          "public_id": "quill/abc"
        }
      ],
      "description": "Premium quality shawl",
      "material": "Pure Cashmere Wool",
      "sizing": "L 175cm W 33cm",
      "weight": "130gsm",
      "status": "active",
      "_id": "675c9f8e8b5e4f001234abcd",
      "rating": {
        "average": 0.0,
        "count": 0
      },
      "is_deleted": false
    }
  ],
  "total": 1,
  "page": 1,
  "pages": 1
}
```

### Get Product by Slug/ID
```bash
curl -X GET "http://localhost:8000/api/v1/products/pashmina-premium-shawl" \
     -H "accept: application/json"
```
**Sample Response:**
```json
{
  "name": "Pashmina shawl",
  "slug": "pashmina-premium-shawl",
  "gender": "male",
  "category": {
    "id": "675c9f8e8b5e4f001234abcd",
    "name": "shawl"
  },
  "type": "shawl",
  "item_number": 1,
  "price": {
    "amount": 1920.0,
    "currency": "PKR"
  },
  "variations": [
    {
      "color": "black",
      "image_url": "https://res.cloudinary.com/dpirlrwv0/image/upload/v1/quill/abc.jpg"
    }
  ],
  "description": "Premium quality shawl",
  "material": "Pure Cashmere Wool",
  "sizing": "L 175cm W 33cm",
  "weight": "130gsm",
  "status": "active",
  "_id": "675c9f8e8b5e4f001234abcd",
  "rating": {
    "average": 0.0,
    "count": 0
  },
  "is_deleted": false
}
```

## Admin API (Requires `x-admin-key: admin-secret-key`)

### Create Product (JSON only)
```bash
curl -X POST "http://localhost:8000/api/v1/admin/products" \
     -H "x-admin-key: admin-secret-key" \
     -H "Content-Type: application/json" \
     -d '{
  "name": "New Product",
  "slug": "new-product",
  "gender": "male",
  "category": {"id": "675c9f8e8b5e4f001234abcd", "name": "shawl"},
  "type": "shawl",
  "item_number": 4,
  "price": {"amount": 3000, "currency": "PKR"},
  "variations": [{"color": "red", "image_url": "http://example.com/img.jpg"}],
  "description": "Product Description",
  "material": "Pure Cashmere Wool",
  "sizing": "L 175cm W 33cm",
  "weight": "130gsm",
  "status": "active"
}'
```

### Create Product with File Upload (Hybrid)
```bash
curl -X POST "http://localhost:8000/api/v1/admin/products" \
     -H "x-admin-key: admin-secret-key" \
     -F 'product_data={
  "name": "Pashmina Background",
  "slug": "pashmina-bg",
  "gender": "male",
  "category": {"id": "675c9f8e8b5e4f001234abcd", "name": "shawl"},
  "type": "shawl",
  "item_number": 5,
  "price": {"amount": 2500, "currency": "PKR"},
  "variations": [{"color": "blue", "image_url": null}],
  "description": "Deep background upload description",
  "material": "Pure Cashmere Wool",
  "sizing": "L 175cm W 33cm",
  "weight": "130gsm",
  "status": "active"
}' \
     -F 'files=@image.jpg'
```

### Update Product (Hybrid)
```bash
curl -X PUT "http://localhost:8000/api/v1/admin/products/675c9f8e8b5e4f001234abcd" \
     -H "x-admin-key: admin-secret-key" \
     -F 'product_data={
  "name": "Updated Product Name",
  "slug": "updated-product-slug",
  "gender": "female",
  "category": {"id": "675c9f8e8b5e4f001234abcd", "name": "updated-category"},
  "type": "luxury-shawl",
  "item_number": 10,
  "price": {"amount": 5000, "currency": "PKR"},
  "description": "Updated detailed description",
  "material": "Pure Cashmere Wool (Updated)",
  "sizing": "L 180cm W 35cm",
  "weight": "140gsm",
  "status": "active",
  "variations": [
    {
      "color": "gold", 
      "image_url": null,
      "public_id": null
    },
    {
      "color": "silver",
      "image_url": "http://existing-image.com/silver.jpg",
      "public_id": "quill/existing_silver"
    }
  ]
}' \
     -F 'files=@gold_image.jpg'
```
*Note: Variations without `image_url` but with matching files in the `files` array will have their images uploaded to Cloudinary in the background. Existing images are automatically cleaned up if replaced.*

### Update Product Status
```bash
curl -X PATCH "http://localhost:8000/api/v1/admin/products/675c9f8e8b5e4f001234abcd/status" \
     -H "x-admin-key: admin-secret-key" \
     -H "Content-Type: application/json" \
     -d '{"status": "archived"}'
```

### Delete Product (Soft Delete)
```bash
curl -X DELETE "http://localhost:8000/api/v1/admin/products/675c9f8e8b5e4f001234abcd" \
     -H "x-admin-key: admin-secret-key"
```

### List Products (Admin)
```bash
curl -X GET "http://localhost:8000/api/v1/admin/products?skip=0&limit=10&status=active" \
     -H "x-admin-key: admin-secret-key"
```
**Sample Response:**
```json
{
  "items": [
    {
      "name": "Pashmina shawl",
      "slug": "pashmina-premium-shawl",
      "gender": "male",
      "category": {"id": "...", "name": "shawl"},
      "type": "shawl",
      "item_number": 1,
      "price": {"amount": 1920.0, "currency": "PKR"},
      "variations": [...],
      "description": "...",
      "material": "Pure Cashmere Wool",
      "sizing": "L 175cm W 33cm",
      "weight": "130gsm",
      "status": "active",
      "_id": "675c9f8e8b5e4f001234abcd",
      "rating": {"average": 0.0, "count": 0},
      "is_deleted": false
    }
  ],
  "total": 1,
  "page": 1,
  "pages": 1
}
```


### Create Category
```bash
curl -X POST "http://localhost:8000/api/v1/admin/categories" \
     -H "x-admin-key: admin-secret-key" \
     -H "Content-Type: application/json" \
     -d '{
  "name": "Shawls",
  "slug": "shawls",
  "description": "All kinds of shawls"
}'
```

### List Categories
```bash
curl -X GET "http://localhost:8000/api/v1/admin/categories" \
     -H "x-admin-key: admin-secret-key"
```

### Trigger Product Scraper
```bash
curl -X POST "http://localhost:8000/api/v1/admin/scrape" \
     -H "x-admin-key: admin-secret-key"
```
**Sample Response:**
```json
{
  "message": "Scraper started in the background"
}
```
*Note: This starts a long-running process that crawls external Shopify collections, saves products to the database, updates the CSV file, and sends an email notification on completion.*

### List Scraped Products (Pre-filled)
```bash
curl -X GET "http://localhost:8000/api/v1/admin/scraped-products?skip=0&limit=10" \
     -H "x-admin-key: admin-secret-key"
```
**Sample Response:**
```json
{
  "items": [
    {
      "scraped_id": "697e45ce6e349282db880095",
      "name": "Luxury Shawl - Deep Berry Plum Cashmere",
      "slug": "luxury-shawl-deep-berry-plum-cashmere",
      "gender": "female",
      "category": {
        "id": "675c9f8e8b5e4f001234abcd",
        "name": "shawl"
      },
      "type": "shawl",
      "item_number": 42,
      "price": {
        "amount": 239.0,
        "currency": "PKR"
      },
      "variations": [
        {
          "color": "Deep Berry Plum",
          "image_url": "https://cdn.shopify.com/...",
          "public_id": null
        }
      ],
      "description": "...",
      "material": "Cashmere 80% Silk 20%",
      "sizing": "L 200cm x W 85cm",
      "weight": "180gsm",
      "status": "active",
      "origin": "India"
    }
  ],
  "count": 1,
  "total_scraped": 250
}
```
*Note: This route maps raw scraped data to the main Product schema format, pre-filling defaults like gender and looking up category IDs.*

### Review Scraped Data:
bash
curl -X GET "http://localhost:8000/api/v1/admin/scraped-products" \
     -H "x-admin-key: admin-secret-key"


## Reviews API

### Create Review
```bash
curl -X POST "http://localhost:8000/api/v1/reviews/" \
     -H "Content-Type: application/json" \
     -d '{
  "product_id": "675c9f8e8b5e4f001234abcd",
  "rating": 5,
  "text": "Excellent quality!",
  "user_name": "Hamza"
}'
```

### List Reviews for Product
```bash
curl -X GET "http://localhost:8000/api/v1/reviews/675c9f8e8b5e4f001234abcd"
```

### Vote Helpful on Review
```bash
curl -X POST "http://localhost:8000/api/v1/reviews/675c9f8e8b5e4f001234abcd/vote"
```

## Uploads API (Requires `x-admin-key`)

### Upload Image
```bash
curl -X POST "http://localhost:8000/api/v1/uploads/image" \
     -H "x-admin-key: admin-secret-key" \
     -F "file=@image.jpg"
```
**Sample Response:**
```json
{
  "image_url": "https://res.cloudinary.com/dpirlrwv0/image/upload/v1/quill/image.jpg",
  "public_id": "quill/image"
}
```

### Delete Image
```bash
curl -X DELETE "http://localhost:8000/api/v1/uploads/image?public_id=quill/image" \
     -H "x-admin-key: admin-secret-key"
```
