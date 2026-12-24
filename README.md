# To-Do List API

- **Author:** Isa Jafarli
- **Group:** Individual submission (SWE_P2)
- **Version:** `1.0.0`

A small REST web service for managing per-user tasks with FastAPI, SQLite, API-key authentication, structured JSON logging, rate limiting, automated CI checks, and Docker packaging.

## Project Structure
- `src/` - application source code (`main.py`, `auth.py`, `config.py`, `db.py`, `observability.py`, `schemas.py`)
- `tests/` - automated `pytest` suite (`test_api.py`)
- `docs/` - `openapi.json`, `security.md`, `slo.md`, `CHANGELOG.md`
- `.github/workflows/ci.yml` - GitHub Actions CI (`ruff`, `pytest --cov`, `pip-audit`)
- `Dockerfile` - single-command container build

## Configuration (Environment Variables)
See `.env.example`:
- `APP_PORT` (default: `8000`) - port the server listens on
- `DATABASE_PATH` (default: `tasks.db` locally, `/data/tasks.db` in Docker) - SQLite file location
- `API_KEYS` - comma-separated `user:key` pairs (e.g. `user_a:your-secret-a,user_b:your-secret-b`)
- `RATE_LIMIT_PER_MINUTE` (default: `60`) - max requests per minute per key/IP
- `LOG_LEVEL` (default: `INFO`) - logging level

## Authentication
Generate your own random keys (do not commit them) and pass them via `API_KEYS`. Send the key in the `X-API-Key` HTTP header on all `/v1/*` requests:

    X-API-Key: your-secret-a

Each user can only view, update, or delete their own tasks (`403 Forbidden` otherwise).

## Local Install, Run & Test (Windows PowerShell)

    python -m venv .venv
    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt

    $env:API_KEYS="user_a:demo-key-a,user_b:demo-key-b"
    uvicorn src.main:app --reload

Open `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)` or `[http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)`.

Run lint, tests with coverage, and dependency security scan:

    ruff check src tests
    pytest --cov=src --cov-report=term-missing
    pip-audit -r requirements.txt

## Run with Docker (Single Command)

Build the image:

    docker build -t todo-api .

Start the container:

    docker run --rm -p 8000:8000 -e API_KEYS="user_a:demo-key-a,user_b:demo-key-b" todo-api

Then open `[http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)` or `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`.

## API Endpoints
- `GET /health` - health and SQLite connectivity check
- `POST /v1/tasks` - create a task
- `GET /v1/tasks` - list your tasks (optional `?status=todo|in_progress|done`)
- `GET /v1/tasks/{task_id}` - get a task you own
- `PATCH /v1/tasks/{task_id}` - update a task you own
- `DELETE /v1/tasks/{task_id}` - delete a task you own

Full OpenAPI specification: `docs/openapi.json`.
