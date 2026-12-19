"""Репозиторий пользователей."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


class UserRepository:
    """Доступ к таблице ``users``."""

    def __init__(self, session: Session) -> None:
        """Сохраняет сессию SQLAlchemy."""
        self._session = session

    def get_by_username(self, username: str) -> User | None:
        """Ищет пользователя по логину."""
        stmt = select(User).where(User.username == username)
        return self._session.scalars(stmt).first()

    def add(self, user: User) -> User:
        """Добавляет пользователя в сессию."""
        self._session.add(user)
        self._session.flush()
        return user
