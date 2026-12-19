"""Зависимости FastAPI: сессия БД, текущий пользователь, менеджер запусков."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_session_factory
from app.models import AuthToken, User, utcnow
from app.repositories.tokens import TokenRepository
from app.security import hash_token
from app.services.run_manager import RunManager

bearer_scheme = HTTPBearer(
    auto_error=False, description="Токен, полученный в POST /auth/login"
)


def get_db() -> Iterator[Session]:
    """Выдаёт сессию БД на время запроса."""
    with get_session_factory()() as session:
        yield session


def get_run_manager(request: Request) -> RunManager:
    """Возвращает менеджер фонового выполнения запусков."""
    return request.app.state.run_manager


def _unauthorized(detail: str) -> HTTPException:
    """Формирует ответ 401."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_token(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    session: Annotated[Session, Depends(get_db)],
) -> AuthToken:
    """Проверяет токен из заголовка Authorization: Bearer <токен>."""
    if credentials is None:
        raise _unauthorized("Нужен заголовок Authorization: Bearer <токен>")
    token = TokenRepository(session).get_valid(
        hash_token(credentials.credentials), utcnow()
    )
    if token is None or not token.user.is_active:
        raise _unauthorized("Токен недействителен или истёк")
    return token


def get_current_user(
    token: Annotated[AuthToken, Depends(get_current_token)],
) -> User:
    """Возвращает пользователя, которому принадлежит токен."""
    return token.user
