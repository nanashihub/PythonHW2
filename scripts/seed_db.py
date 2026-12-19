"""Первичное заполнение БД: таблицы, типы задач и пользователи.

Запуск:  python -m scripts.seed_db
Список пользователей можно задать переменной SEED_USERS в формате
``логин:пароль,логин:пароль``.
"""
import os

from sqlalchemy.orm import Session

from app.database import get_session_factory, init_db
from app.models import User
from app.repositories.users import UserRepository
from app.security import hash_password
from app.services.task_catalog import sync_task_types

DEFAULT_USERS = "alice:alice-pass,bob:bob-pass,demo:demo"


def parse_users(raw: str) -> list[tuple[str, str]]:
    """Разбирает строку ``логин:пароль,...`` в список пар."""
    pairs = []
    for item in raw.split(","):
        if ":" in item:
            login, password = item.strip().split(":", 1)
            pairs.append((login, password))
    return pairs


def seed(session: Session, users: list[tuple[str, str]]) -> list[str]:
    """Создаёт типы задач и недостающих пользователей."""
    sync_task_types(session)
    repo = UserRepository(session)
    created = []
    for login, password in users:
        if repo.get_by_username(login) is None:
            repo.add(
                User(
                    username=login,
                    password_hash=hash_password(password),
                    full_name=login.capitalize(),
                )
            )
            created.append(login)
    session.commit()
    return created


def main() -> None:
    """Создаёт таблицы и заполняет их начальными данными."""
    init_db()
    users = parse_users(os.environ.get("SEED_USERS", DEFAULT_USERS))
    with get_session_factory()() as session:
        created = seed(session, users)
    print("Типы задач синхронизированы.")
    print("Созданы пользователи:", ", ".join(created) or "новых нет")


if __name__ == "__main__":
    main()
