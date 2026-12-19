"""Общие фикстуры: изолированная папка данных и клиент FastAPI."""
import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="backend-tests-")
os.environ["DATA_DIR"] = _TMP  # до импорта приложения

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import get_session_factory, init_db  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed_db import seed  # noqa: E402


@pytest.fixture(scope="session")
def client():
    """Клиент приложения с запущенным менеджером фоновых задач."""
    init_db()
    with get_session_factory()() as session:
        seed(session, [("alice", "a-pass"), ("bob", "b-pass")])
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str) -> dict:
    """Возвращает заголовки авторизации для пользователя."""
    response = client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def alice(client):
    """Заголовки авторизации alice."""
    return login(client, "alice", "a-pass")


@pytest.fixture(scope="session")
def bob(client):
    """Заголовки авторизации bob."""
    return login(client, "bob", "b-pass")
