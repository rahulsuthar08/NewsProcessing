# News Processing and Classification API

FastAPI boilerplate for ingesting news articles, validating cleaned payloads, and listing articles with case-insensitive filters. Built with **FastAPI**, **SQLAlchemy**, and **SQLite**.

---

## Overview

This project exposes a small REST API for the news processing pipeline:

1. **Create article** — accepts article metadata, cleans string/URL values, validates them, then persists to SQLite.
2. **List articles** — returns paginated serialized articles with optional filters on `status` and `company_name` (both case-insensitive).

Key design choices:

- **Clean → validate → persist** for create requests
- **Unique** `url` enforced at both API and database levels
- **Enum status**: `Pending`, `Processing`, `Completed`, `Failed`
- **Centralized exception handling** with JSON error bodies and `error_code`
- **File + console logging** under `logs/app.log`

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| API | FastAPI |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Database | SQLite |
| Server | Uvicorn |
| Config | pydantic-settings (`.env`) |

---

## Project Structure

```text
NewsProcessingProject/
├── .venv/                      # Virtual environment
├── .env                        # Local environment config (not committed)
├── .env.example                # Example environment variables
├── .gitignore
├── requirements.txt
├── news_articles.db            # SQLite DB (created at runtime)
├── logs/                       # Application logs (created at runtime)
│   └── app.log
└── app/
    ├── __init__.py
    ├── main.py                 # FastAPI entrypoint
    ├── article/
    │   ├── __init__.py
    │   ├── enums.py            # ArticleStatus enum
    │   ├── models.py           # SQLAlchemy Article model
    │   ├── schemas.py          # Pydantic request/response schemas
    │   ├── service.py          # Business logic / DB operations
    │   └── router.py           # HTTP endpoints
    └── core/
        ├── __init__.py
        ├── config.py           # Settings from .env
        ├── database.py         # Engine, session, Base
        ├── logger.py           # Rotating file + console logging
        └── exceptions.py       # Domain errors + handlers
```

---

## Data Model

### Article

| Field | Type | Notes |
|-------|------|--------|
| `id` | integer | Primary key, auto-increment |
| `company_name` | string(255) | Required, indexed |
| `url` | string(2048) | Required, **unique** (API + DB) |
| `title` | string(500) | Required |
| `content` | text | Required |
| `summary` | text | Optional |
| `status` | enum | `Pending` \| `Processing` \| `Completed` \| `Failed` |
| `created_at` | datetime (UTC) | Set automatically on create |

### Status Enum

| Value | Description |
|-------|-------------|
| `Pending` | Default when created |
| `Processing` | Classification / processing in progress |
| `Completed` | Processing finished successfully |
| `Failed` | Processing failed |

Status values are accepted case-insensitively on create and on query filters (`pending`, `PENDING`, `Pending` all work).

---

## Prerequisites

- Python **3.11+** (tested with 3.13)
- `pip` and ability to create a virtual environment

---

## Setup

### 1. Clone / open the project

```bash
cd NewsProcessingProject
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

Copy the example env file if needed:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Default `.env` values:

```env
APP_NAME=News Processing and Classification API
APP_VERSION=1.0.0
APP_ENV=development
DEBUG=true
DATABASE_URL=sqlite:///./news_articles.db
LOG_LEVEL=INFO
LOG_DIR=logs
LOG_FILE=app.log
API_PREFIX=/api/v1
```

### 5. Run the API

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

| Resource | URL |
|----------|-----|
| API base | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| Health | http://127.0.0.1:8000/health |

On startup the app creates SQLite tables automatically.

---

## API Reference

Base path: `/api/v1`

### Health check

```http
GET /health
```

**Response** `200`

```json
{ "status": "ok" }
```

---

### Create article

```http
POST /api/v1/articles
Content-Type: application/json
```

**Request body**

| Field | Required | Description |
|-------|----------|-------------|
| `company_name` | yes | Company name (trimmed / whitespace-normalized) |
| `url` | yes | Unique article URL (`http://` or `https://`) |
| `title` | yes | Article title |
| `content` | yes | Full article content |
| `summary` | no | Optional summary |
| `status` | no | Defaults to `Pending` |

**Example**

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/articles" ^
  -H "Content-Type: application/json" ^
  -d "{\"company_name\":\"  Acme Corp  \",\"url\":\"https://example.com/news/1\",\"title\":\"  Market Update  \",\"content\":\"Full article body here.\",\"summary\":\"Short summary\",\"status\":\"pending\"}"
```

**macOS / Linux:**

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/articles" \
  -H "Content-Type: application/json" \
  -d '{
    "company_name": "  Acme Corp  ",
    "url": "https://example.com/news/1",
    "title": "  Market Update  ",
    "content": "Full article body here.",
    "summary": "Short summary",
    "status": "pending"
  }'
```

**Response** `201 Created`

```json
{
  "id": 1,
  "company_name": "Acme Corp",
  "url": "https://example.com/news/1",
  "title": "Market Update",
  "content": "Full article body here.",
  "summary": "Short summary",
  "status": "Pending",
  "created_at": "2026-12-08T05:00:00.000000+00:00"
}
```

Cleaning applied before validation:

- Trims and collapses internal whitespace on strings
- Rejects empty / whitespace-only required fields
- Requires `http://` or `https://` URLs with a valid host
- Strips URL fragments
- Normalizes status case-insensitively

---

### List articles

```http
GET /api/v1/articles
GET /api/v1/articles?page=1&page_size=10
GET /api/v1/articles?status=Pending
GET /api/v1/articles?company_name=Acme%20Corp
GET /api/v1/articles?status=completed&company_name=acme%20corp&page=2&page_size=5
```

| Query param | Required | Default | Behavior |
|-------------|----------|---------|----------|
| `status` | no | — | Case-insensitive enum match |
| `company_name` | no | — | Case-insensitive exact match after trim |
| `page` | no | `1` | 1-based page number (`>= 1`) |
| `page_size` | no | `10` | Items per page (`1`–`100`) |

**Examples**

```bash
curl "http://127.0.0.1:8000/api/v1/articles"
curl "http://127.0.0.1:8000/api/v1/articles?page=2&page_size=5"
curl "http://127.0.0.1:8000/api/v1/articles?status=PENDING&page=1&page_size=20"
curl "http://127.0.0.1:8000/api/v1/articles?company_name=acme%20corp"
```

**Response** `200 OK`

```json
{
  "total": 25,
  "page": 1,
  "page_size": 10,
  "total_pages": 3,
  "items": [
    {
      "id": 1,
      "company_name": "Acme Corp",
      "url": "https://example.com/news/1",
      "title": "Market Update",
      "content": "Full article body here.",
      "summary": "Short summary",
      "status": "Pending",
      "created_at": "2026-12-08T05:00:00.000000+00:00"
    }
  ]
}
```

Pagination notes:

- `total` is the full filtered count (not just the current page)
- `total_pages` is `ceil(total / page_size)` (`0` when there are no rows)
- Out-of-range pages return an empty `items` array with the same `total` / `total_pages`
- Invalid `page` / `page_size` (e.g. `page=0`, `page_size=101`) return `422`

---

## HTTP Status Codes

| Code | When |
|------|------|
| `200` | List / health success |
| `201` | Article created |
| `400` | Invalid query filter (e.g. unknown status, empty filter) |
| `409` | Duplicate URL (API check or DB unique constraint) |
| `422` | Validation failed after cleaning, or invalid pagination params |
| `500` | Unexpected server / database error |

### Error response shape

```json
{
  "detail": "An article with this URL already exists: https://example.com/news/1",
  "error_code": "ARTICLE_URL_CONFLICT"
}
```

| `error_code` | Meaning |
|--------------|---------|
| `ARTICLE_URL_CONFLICT` | Duplicate URL |
| `INVALID_QUERY_PARAMETER` | Bad query filter |
| `VALIDATION_ERROR` | Request body validation failed |
| `INTEGRITY_ERROR` | DB constraint violation |
| `DATABASE_ERROR` | SQLAlchemy / DB failure |
| `INTERNAL_SERVER_ERROR` | Unhandled exception |

---

## Edge Cases Handled

| Case | Result |
|------|--------|
| Duplicate `url` | `409 Conflict` |
| Whitespace-only `title` / `company_name` / `content` | `422` |
| Non-http(s) URL (`ftp://...`) | `422` |
| Case variants of status (`pending`, `PENDING`) | Accepted |
| Invalid status filter on GET | `400` |
| Empty `status` or `company_name` query | `400` |
| Unexpected exceptions | `500` + logged to file |

---

## Logging

Logging is configured in `app/core/logger.py`.

- **Console** output for local development
- **Rotating file** at `logs/app.log` (5 MB × 5 backups)
- Unhandled exceptions and DB errors are written with stack traces

Example log line:

```text
2026-12-08 10:44:19 | INFO | news_processing.article.service | service.py:40 | Article created | id=1 | url=https://example.com/news/1 | status=Pending
```

---

## Useful Commands

```bash
# Activate venv (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install / refresh dependencies
pip install -r requirements.txt

# Run API with auto-reload
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Run on a custom port
uvicorn app.main:app --reload --port 8080

# Health check
curl http://127.0.0.1:8000/health

# Run Celery in separate terminal :
python -m celery -A app.celery_worker.worker worker --loglevel=info --pool=solo
```

---

## Notes for Integration

- Prefer Swagger at `/docs` while wiring clients.
- Treat `error_code` as a stable machine-readable signal for retries and UI messaging.
- `url` uniqueness is the primary natural key for article ingestion — always handle `409`.
- Filters on list are exact (after case-normalization), not partial / fuzzy search.

---

## License

Internal / project use unless otherwise specified.
