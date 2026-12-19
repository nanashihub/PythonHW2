"""Подключение к БД и фабрика сессий SQLAlchemy."""
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Базовый класс всех ORM-моделей."""


@lru_cache
def get_engine() -> Engine:
    """Создаёт (один раз на процесс) движок SQLAlchemy."""
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.results_dir.mkdir(parents=True, exist_ok=True)

    is_sqlite = settings.database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False, "timeout": 30}
    engine = create_engine(
        settings.database_url,
        connect_args=connect_args if is_sqlite else {},
    )
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _record) -> None:
            """Включает WAL и внешние ключи для каждого соединения."""
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

    return engine


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Возвращает фабрику сессий, привязанную к движку."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def init_db() -> None:
    """Создаёт все таблицы, если их ещё нет."""
    from app import models  # noqa: F401  (регистрация моделей в Base)

    Base.metadata.create_all(get_engine())
