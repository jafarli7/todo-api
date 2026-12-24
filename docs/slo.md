# Service Level Objectives (SLOs)

## SLO 1: Availability
- **Target:** **99.5%** of valid requests to `/v1/tasks*` and `/health` succeed (return a non-`5xx` HTTP status code) over a rolling 30-day window.
- **Justification:** As a small single-container task service backed by local SQLite, 99.5% allows roughly 3.6 hours of monthly downtime for planned container restarts, upgrades, or host maintenance while remaining reliable for daily personal use.

## SLO 2: Response Latency
- **Target:** **95%** of requests (p95) to `/health` and `/v1/tasks*` complete in **under 250 ms**.
- **Justification:** All operations perform lightweight single-row or indexed per-owner SQLite queries with no external network calls. Keeping p95 under 250 ms keeps the API snappy for interactive clients and surfaces slowdowns (such as disk lock contention) quickly via the `duration_ms` field in structured JSON logs.
