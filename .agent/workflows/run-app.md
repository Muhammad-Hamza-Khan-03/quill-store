---
description: how to run the application
---

// turbo-all
1. Install dependencies
```bash
pip install -r requirements.txt
```

2. Start MongoDB and Redis (if not already running)
```bash
docker-compose up -d redis
```

3. Run the application
```bash
uvicorn app.main:app --reload
```