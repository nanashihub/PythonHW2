"""Интеграционные тесты API."""
import time


def wait_final(client, headers, run_id, timeout=60):
    """Ждёт, пока запуск перейдёт в финальный статус."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/runs/{run_id}", headers=headers).json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.3)
    raise AssertionError("запуск не завершился вовремя")


def test_login_and_auth_required(client):
    """Без токена доступа нет; с неверным паролем — 401."""
    assert client.get("/runs").status_code == 401
    assert client.get(
        "/runs", headers={"Authorization": "Bearer wrong"}
    ).status_code == 401
    bad = client.post(
        "/auth/login", json={"username": "alice", "password": "x"}
    )
    assert bad.status_code == 401


def test_task_types_have_schemas(client, alice):
    """Каталог содержит обе задачи со схемами."""
    items = client.get("/task-types", headers=alice).json()
    names = {item["name"] for item in items}
    assert names == {"busy_wait", "tsp_annealing"}
    for item in items:
        assert "properties" in item["params_schema"]
        assert "properties" in item["result_schema"]


def test_busy_wait_run_with_files(client, alice):
    """Запуск проходит путь pending -> succeeded, есть файл результата."""
    response = client.post(
        "/runs",
        json={"task_type": "busy_wait", "params": {"duration_seconds": 1}},
        headers=alice,
    )
    assert response.status_code == 202
    run_id = response.json()["id"]
    run = wait_final(client, alice, run_id)
    assert run["status"] == "succeeded"
    result = client.get(f"/runs/{run_id}/result", headers=alice).json()
    assert result["data"]["iterations"] > 0
    assert result["files"][0]["name"] == "report.txt"
    download = client.get(result["files"][0]["download_url"], headers=alice)
    assert download.status_code == 200
    assert "iterations=" in download.text


def test_runs_do_not_block_each_other(client, alice):
    """Запуск возвращается мгновенно, даже когда другие задачи считаются."""
    started = time.time()
    ids = [
        client.post(
            "/runs",
            json={"task_type": "busy_wait", "params": {"duration_seconds": 3}},
            headers=alice,
        ).json()["id"]
        for _ in range(3)
    ]
    assert time.time() - started < 2
    for run_id in ids:
        assert wait_final(client, alice, run_id)["status"] == "succeeded"


def test_failed_run_has_error(client, alice):
    """Ошибка задачи сохраняется и отдаётся как описание ошибки."""
    run_id = client.post(
        "/runs",
        json={
            "task_type": "busy_wait",
            "params": {"duration_seconds": 0.2, "fail_at_end": True},
        },
        headers=alice,
    ).json()["id"]
    assert wait_final(client, alice, run_id)["status"] == "failed"
    result = client.get(f"/runs/{run_id}/result", headers=alice).json()
    assert result["status"] == "failed"
    assert "RuntimeError" in result["error"]
    assert result["data"] is None


def test_result_before_finish_is_conflict(client, alice):
    """Результат незавершённого запуска даёт 409."""
    run_id = client.post(
        "/runs",
        json={"task_type": "busy_wait", "params": {"duration_seconds": 2}},
        headers=alice,
    ).json()["id"]
    assert client.get(
        f"/runs/{run_id}/result", headers=alice
    ).status_code == 409
    wait_final(client, alice, run_id)


def test_users_see_only_own_runs(client, alice, bob):
    """Чужие запуски недоступны и не видны в списке."""
    run_id = client.post(
        "/runs",
        json={"task_type": "busy_wait", "params": {"duration_seconds": 0.2}},
        headers=alice,
    ).json()["id"]
    wait_final(client, alice, run_id)
    assert client.get(f"/runs/{run_id}", headers=bob).status_code == 404
    assert client.get(
        f"/runs/{run_id}/result", headers=bob
    ).status_code == 404
    bob_ids = {run["id"] for run in client.get("/runs", headers=bob).json()}
    assert run_id not in bob_ids
    alice_ids = {r["id"] for r in client.get("/runs", headers=alice).json()}
    assert run_id in alice_ids


def test_validation_and_unknown_type(client, alice):
    """Неверные параметры дают 422, неизвестный тип — 404."""
    bad = client.post(
        "/runs",
        json={"task_type": "busy_wait", "params": {"duration_seconds": -5}},
        headers=alice,
    )
    assert bad.status_code == 422
    unknown = client.post(
        "/runs", json={"task_type": "nope", "params": {}}, headers=alice
    )
    assert unknown.status_code == 404


def test_logout_revokes_token(client):
    """После выхода токен перестаёт работать."""
    from tests.conftest import login

    headers = login(client, "bob", "b-pass")
    assert client.get("/runs", headers=headers).status_code == 200
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/runs", headers=headers).status_code == 401
