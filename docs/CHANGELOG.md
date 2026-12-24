# Changelog

All notable changes to this project are documented in this file.
Format follows [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-24
### Added
- Complete OpenAPI 3.1 specification exported to `docs/openapi.json`.
- Security notes (`docs/security.md`), SLO definitions (`docs/slo.md`), and changelog (`docs/CHANGELOG.md`).
- Full `README.md` with setup, testing, Docker, and authentication instructions.

## [0.1.0] - 2026-12-24
### Added
- Versioned REST API (`/v1/tasks`) with create, list (with status filter), get, update, and delete endpoints.
- `GET /health` endpoint checking SQLite connectivity.
- `X-API-Key` authentication with constant-time comparison and per-user ownership checks (`401`/`403`/`404`).
- Consistent JSON error format and Pydantic v2 input validation.
- Structured JSON request logging (`request_id`, `method`, `path`, `status_code`, `duration_ms`).
- Sliding-window rate limiting (`429 Too Many Requests`).
- Automated test suite (`pytest` + coverage), `ruff` linting, `pip-audit` vulnerability scanning in GitHub Actions, and `Dockerfile`.
