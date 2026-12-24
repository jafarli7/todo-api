# Security Notes

## 1. Overview
This service is a small multi-user To-Do List REST API built with FastAPI and SQLite. It uses per-user API keys supplied via the `X-API-Key` header and stores all configuration in environment variables.

## 2. Main Risks and Mitigations

| Risk | Measure Taken |
| :--- | :--- |
| **Unauthorized access (missing/invalid credentials)** | Every `/v1/*` endpoint requires a valid `X-API-Key` header; missing or invalid keys return `401 Unauthorized`. Keys are compared using `secrets.compare_digest` to reduce timing-attack risk. |
| **Broken access control (IDOR / cross-user access)** | Every task stores its `owner`. `GET`, `PATCH`, and `DELETE` on `/v1/tasks/{id}` verify ownership and return `403 Forbidden` if another user attempts access. |
| **Secret leakage in Git** | No API keys, passwords, or `.env` files are stored in the repository. `.gitignore` excludes `.env` and `*.db`, and `.env.example` contains only placeholder values. |
| **SQL injection** | All SQLite queries use parameterized placeholders (`?`). Update column names are strictly derived from validated Pydantic `TaskUpdate` fields. |
| **Malformed input / unexpected crashes** | Pydantic v2 validates lengths, enum values (`todo`, `in_progress`, `done`), and ISO dates (`422`). Global exception handlers return consistent JSON error payloads without leaking stack traces. |
| **Abuse / Denial of Service** | An in-memory sliding-window rate limiter caps requests per key/IP (`RATE_LIMIT_PER_MINUTE`, default `60`) and returns `429 Too Many Requests`. |
| **Vulnerable dependencies** | Every push and PR runs `pip-audit -r requirements.txt` in GitHub Actions and fails the build if a known vulnerability is found. |

## 3. Dependency Scan Results
Scanned with `pip-audit -r requirements.txt`:
- **Status:** Update this line after running `pip-audit` locally/in CI (for example: *No known vulnerabilities found on 2026-12-24.*).
- **Action taken:** Automated scan runs on every push and pull request in `.github/workflows/ci.yml`.
