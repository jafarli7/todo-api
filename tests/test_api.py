from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.db import init_db
from src.main import app, rate_limiter

USER_A_HEADERS = {"X-API-Key": "test-key-a"}
USER_B_HEADERS = {"X-API-Key": "test-key-b"}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_tasks.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("API_KEYS", "user_a:test-key-a,user_b:test-key-b")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60")
    rate_limiter.reset()
    init_db()
    with TestClient(app) as test_client:
        yield test_client


def test_health_ok(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_auth_missing_key(client: TestClient) -> None:
    res = client.get("/v1/tasks")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == 401


def test_auth_invalid_key(client: TestClient) -> None:
    res = client.get("/v1/tasks", headers={"X-API-Key": "wrong-key"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == 401


def test_crud_flow_and_filtering(client: TestClient) -> None:
    create_res = client.post(
        "/v1/tasks",
        headers=USER_A_HEADERS,
        json={"title": "Buy milk", "description": "2L", "status": "todo", "due_date": "2026-12-30"},
    )
    assert create_res.status_code == 201
    task = create_res.json()
    task_id = task["id"]
    assert task["owner"] == "user_a"
    assert task["title"] == "Buy milk"

    list_res = client.get("/v1/tasks", headers=USER_A_HEADERS)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    filter_done = client.get("/v1/tasks?status=done", headers=USER_A_HEADERS)
    assert filter_done.status_code == 200
    assert filter_done.json() == []

    get_res = client.get(f"/v1/tasks/{task_id}", headers=USER_A_HEADERS)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == task_id

    patch_res = client.patch(
        f"/v1/tasks/{task_id}",
        headers=USER_A_HEADERS,
        json={"status": "done"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "done"

    del_res = client.delete(f"/v1/tasks/{task_id}", headers=USER_A_HEADERS)
    assert del_res.status_code == 204

    after_del = client.get(f"/v1/tasks/{task_id}", headers=USER_A_HEADERS)
    assert after_del.status_code == 404


def test_user_isolation_forbidden(client: TestClient) -> None:
    create_res = client.post("/v1/tasks", headers=USER_A_HEADERS, json={"title": "Secret task"})
    task_id = create_res.json()["id"]

    assert client.get(f"/v1/tasks/{task_id}", headers=USER_B_HEADERS).status_code == 403
    assert (
        client.patch(f"/v1/tasks/{task_id}", headers=USER_B_HEADERS, json={"status": "done"}).status_code
        == 403
    )
    assert client.delete(f"/v1/tasks/{task_id}", headers=USER_B_HEADERS).status_code == 403


def test_validation_errors(client: TestClient) -> None:
    empty_title = client.post("/v1/tasks", headers=USER_A_HEADERS, json={"title": ""})
    assert empty_title.status_code == 422
    assert empty_title.json()["error"]["code"] == 422

    bad_status = client.post(
        "/v1/tasks", headers=USER_A_HEADERS, json={"title": "Bad", "status": "unknown"}
    )
    assert bad_status.status_code == 422


def test_empty_patch_returns_400(client: TestClient) -> None:
    create_res = client.post("/v1/tasks", headers=USER_A_HEADERS, json={"title": "Task"})
    task_id = create_res.json()["id"]
    res = client.patch(f"/v1/tasks/{task_id}", headers=USER_A_HEADERS, json={})
    assert res.status_code == 400


def test_rate_limit_returns_429(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    rate_limiter.reset()
    assert client.get("/v1/tasks", headers=USER_A_HEADERS).status_code == 200
    assert client.get("/v1/tasks", headers=USER_A_HEADERS).status_code == 200
    blocked = client.get("/v1/tasks", headers=USER_A_HEADERS)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == 429
