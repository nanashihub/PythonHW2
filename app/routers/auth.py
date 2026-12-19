"""Маршруты аутентификации."""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.dependencies import get_current_token, get_db
from app.models import AuthToken, utcnow
from app.repositories.tokens import TokenRepository
from app.repositories.users import UserRepository
from app.schemas import LoginRequest, TokenResponse
from app.security import generate_token, hash_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest, session: Annotated[Session, Depends(get_db)]
) -> TokenResponse:
    """Проверяет логин и пароль и выдаёт токен доступа."""
    user = UserRepository(session).get_by_username(body.username)
    if (
        user is None
        or not user.is_active
        or not verify_password(body.password, user.password_hash)
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль"
        )
    token = generate_token()
    expires_at = utcnow() + timedelta(seconds=get_settings().token_ttl_seconds)
    TokenRepository(session).create(user.id, hash_token(token), expires_at)
    session.commit()
    return TokenResponse(access_token=token, expires_at=expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token: Annotated[AuthToken, Depends(get_current_token)],
    session: Annotated[Session, Depends(get_db)],
) -> None:
    """Отзывает текущий токен."""
    TokenRepository(session).revoke(token)
    session.commit()
