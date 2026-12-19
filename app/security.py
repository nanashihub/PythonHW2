"""Хэширование паролей и выпуск токенов."""
import hashlib
import hmac
import secrets

_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Возвращает строку вида ``pbkdf2_sha256$итерации$соль$хэш``."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), _ITERATIONS
    )
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Проверяет пароль по сохранённому хэшу (в постоянное время)."""
    try:
        _algo, iterations, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        )
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), expected)


def generate_token() -> str:
    """Генерирует случайный непрозрачный токен."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Хэш токена для хранения в БД (сам токен в БД не сохраняется)."""
    return hashlib.sha256(token.encode()).hexdigest()
