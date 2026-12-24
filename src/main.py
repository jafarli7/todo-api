import time
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.auth import get_current_user
from src.db import check_db, get_connection, init_db
from src.observability import RateLimiter, configure_logging
from src.schemas import ErrorResponse, TaskCreate, TaskResponse, TaskStatus, TaskUpdate

logger = configure_logging()
rate_limiter = RateLimiter()

EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    yield


app = FastAPI(
    title="To-Do List API",
    version="1.0.0",
    description="Small REST API for managing per-user tasks.",
    lifespan=lifespan,
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid API key"},
        403: {"model": ErrorResponse, "description": "Access denied"},
        404: {"model": ErrorResponse, "description": "Task not found"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
    },
)


def _error_payload(
    code: int,
    message: str,
    details: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {"code": code, "message": message}
    if details is not None:
        payload["details"] = details
    return {"error": payload}


@app.middleware("http")
async def logging_and_rate_limit_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    if request.url.path not in EXEMPT_PATHS:
        client_id = request.headers.get("X-API-Key") or (
            request.client.host if request.client else "unknown"
        )
        if not rate_limiter.allow(client_id):
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.warning(
                "rate_limit_exceeded",
                extra={
                    "extra_fields": {
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": 429,
                        "duration_ms": duration_ms,
                    }
                },
            )
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=_error_payload(429, "Rate limit exceeded. Try again later."),
                headers={"X-Request-ID": request_id},
            )

    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "http_request",
        extra={
            "extra_fields": {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            }
        },
    )
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_payload(exc.status_code, str(exc.detail)),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    cleaned = [
        {"field": ".".join(str(p) for p in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_error_payload(422, "Request validation failed", cleaned),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_error_payload(500, "Internal server error"),
    )


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _row_to_task(row: object) -> TaskResponse:
    return TaskResponse(
        id=row["id"],  # type: ignore[index]
        owner=row["owner"],  # type: ignore[index]
        title=row["title"],  # type: ignore[index]
        description=row["description"],  # type: ignore[index]
        status=TaskStatus(row["status"]),  # type: ignore[index]
        due_date=row["due_date"],  # type: ignore[index]
        created_at=row["created_at"],  # type: ignore[index]
        updated_at=row["updated_at"],  # type: ignore[index]
    )


def _get_owned_task_or_error(task_id: int, current_user: str) -> TaskResponse:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if row["owner"] != current_user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this task",
        )
    return _row_to_task(row)


@app.get("/health", tags=["Health"])
def health_check() -> JSONResponse:
    if not check_db():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": "unreachable"},
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"status": "ok", "database": "ok"},
    )


@app.post(
    "/v1/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Tasks"],
)
def create_task(
    payload: TaskCreate,
    current_user: str = Depends(get_current_user),
) -> TaskResponse:
    now = _utc_now()
    due_str = payload.due_date.isoformat() if payload.due_date else None
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (owner, title, description, status, due_date, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (current_user, payload.title, payload.description, payload.status.value, due_str, now, now),
        )
        task_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return _row_to_task(row)


@app.get("/v1/tasks", response_model=list[TaskResponse], tags=["Tasks"])
def list_tasks(
    task_status: TaskStatus | None = Query(default=None, alias="status"),
    current_user: str = Depends(get_current_user),
) -> list[TaskResponse]:
    with get_connection() as conn:
        if task_status is not None:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE owner = ? AND status = ? ORDER BY id DESC",
                (current_user, task_status.value),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE owner = ? ORDER BY id DESC",
                (current_user,),
            ).fetchall()
    return [_row_to_task(row) for row in rows]


@app.get("/v1/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def get_task(
    task_id: int,
    current_user: str = Depends(get_current_user),
) -> TaskResponse:
    return _get_owned_task_or_error(task_id, current_user)


@app.patch("/v1/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: str = Depends(get_current_user),
) -> TaskResponse:
    _get_owned_task_or_error(task_id, current_user)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update",
        )
    if "due_date" in updates and updates["due_date"] is not None:
        updates["due_date"] = updates["due_date"].isoformat()
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value
    updates["updated_at"] = _utc_now()

    set_clause = ", ".join(f"{col} = ?" for col in updates)
    values = list(updates.values()) + [task_id]
    with get_connection() as conn:
        conn.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return _row_to_task(row)


@app.delete(
    "/v1/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Tasks"],
)
def delete_task(
    task_id: int,
    current_user: str = Depends(get_current_user),
) -> Response:
    _get_owned_task_or_error(task_id, current_user)
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
