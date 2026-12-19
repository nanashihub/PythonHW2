"""Настройки приложения, читаемые из переменных окружения."""
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Параметры сервиса."""

    data_dir: Path
    database_url: str
    token_ttl_seconds: int
    max_parallel_runs: int

    @property
    def results_dir(self) -> Path:
        """Папка, в которую задачи записывают файлы результатов."""
        return self.data_dir / "results"


@lru_cache
def get_settings() -> Settings:
    """Читает настройки из окружения (результат кэшируется).

    Переменные окружения:
        DATA_DIR            папка данных (БД и файлы результатов);
        DATABASE_URL        строка подключения SQLAlchemy;
        TOKEN_TTL_SECONDS   время жизни токена в секундах;
        MAX_PARALLEL_RUNS   максимум одновременно считающихся задач.
    """
    data_dir = Path(os.environ.get("DATA_DIR", "./data")).resolve()
    default_url = f"sqlite:///{data_dir / 'app.db'}"
    return Settings(
        data_dir=data_dir,
        database_url=os.environ.get("DATABASE_URL", default_url),
        token_ttl_seconds=int(os.environ.get("TOKEN_TTL_SECONDS", "3600")),
        max_parallel_runs=int(os.environ.get("MAX_PARALLEL_RUNS", "8")),
    )
