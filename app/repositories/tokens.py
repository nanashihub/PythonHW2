"""Репозиторий токенов доступа."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import AuthToken


class TokenRepository:
    """Доступ к таблице ``auth_tokens``."""

    def __init__(self, session: Session) -> None:
        """Сохраняет сессию SQLAlchemy."""
        self._session = session

    def create(
        self, user_id: int, token_hash: str, expires_at: datetime
    ) -> AuthToken:
        """Сохраняет новый токен (в виде хэша)."""
        token = AuthToken(
            user_id=user_id, token_hash=token_hash, expires_at=expires_at
        )
        self._session.add(token)
        self._session.flush()
        return token

    def get_valid(self, token_hash: str, now: datetime) -> AuthToken | None:
        """Возвращает действующий (не отозванный, не истёкший) токен."""
        stmt = (
            select(AuthToken)
            .options(joinedload(AuthToken.user))
            .where(
                AuthToken.token_hash == token_hash,
                AuthToken.revoked.is_(False),
                AuthToken.expires_at > now,
            )
        )
        return self._session.scalars(stmt).first()

    def revoke(self, token: AuthToken) -> None:
        """Отзывает токен."""
        token.revoked = True
