"""Pydantic-схемы запросов и ответов API."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models import RunStatus


class LoginRequest(BaseModel):
    """Тело запроса аутентификации."""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    """Выданный токен доступа."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime = Field(description="Срок действия токена (UTC).")


class TaskTypeOut(BaseModel):
    """Описание типа задачи со схемами параметров и результата."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    title: str
    description: str
    params_schema: dict[str, Any]
    result_schema: dict[str, Any]


class RunCreate(BaseModel):
    """Запрос на запуск задачи."""

    task_type: str = Field(description="Имя типа задачи.")
    params: dict[str, Any] = Field(
        default_factory=dict, description="Параметры задачи."
    )


class RunOut(BaseModel):
    """Состояние запуска задачи."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_type: str = Field(validation_alias="task_type_name")
    status: RunStatus
    progress: float = Field(description="Доля выполнения, 0..1.")
    params: dict[str, Any]
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class FileOut(BaseModel):
    """Файл результата."""

    id: int
    name: str
    media_type: str
    size_bytes: int
    path: str = Field(description="Путь относительно папки данных DATA_DIR.")
    download_url: str


class ResultOut(BaseModel):
    """Результат запуска или описание ошибки."""

    run_id: int
    status: RunStatus
    error: str | None = None
    data: dict[str, Any] | None = None
    files: list[FileOut] = Field(default_factory=list)
