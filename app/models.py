"""ORM-модели SQLAlchemy: таблицы приложения."""
import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Текущее время UTC без tzinfo (в таком виде оно хранится в БД)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RunStatus(str, enum.Enum):
    """Статусы запуска задачи."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


def _enum_values(enum_class: type[enum.Enum]) -> list[str]:
    """Возвращает значения перечисления для хранения в БД."""
    return [member.value for member in enum_class]


class User(Base):
    """Пользователь бэкенда."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    full_name: Mapped[str] = mapped_column(String(128), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    tokens: Mapped[list["AuthToken"]] = relationship(back_populates="user")
    runs: Mapped[list["Run"]] = relationship(back_populates="user")


class AuthToken(Base):
    """Токен доступа (в БД хранится только SHA-256 хэш токена)."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="tokens")


class TaskType(Base):
    """Тип задачи: описание и JSON-схемы параметров и результата."""

    __tablename__ = "task_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text, default="")
    params_schema: Mapped[dict[str, Any]] = mapped_column(JSON)
    result_schema: Mapped[dict[str, Any]] = mapped_column(JSON)

    runs: Mapped[list["Run"]] = relationship(back_populates="task_type")


class Run(Base):
    """Запуск задачи пользователем."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    task_type_id: Mapped[int] = mapped_column(ForeignKey("task_types.id"))
    status: Mapped[RunStatus] = mapped_column(
        Enum(
            RunStatus,
            native_enum=False,
            length=16,
            values_callable=_enum_values,
        ),
        default=RunStatus.PENDING,
        index=True,
    )
    params: Mapped[dict[str, Any]] = mapped_column(JSON)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    user: Mapped[User] = relationship(back_populates="runs")
    task_type: Mapped[TaskType] = relationship(back_populates="runs")
    result: Mapped["Result | None"] = relationship(
        back_populates="run", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def task_type_name(self) -> str:
        """Имя типа задачи (для сериализации)."""
        return self.task_type.name


class Result(Base):
    """Результат успешно завершённого запуска (данные в виде JSON)."""

    __tablename__ = "results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), unique=True
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    run: Mapped[Run] = relationship(back_populates="result")
    files: Mapped[list["ResultFile"]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )


class ResultFile(Base):
    """Файл, созданный задачей (путь указан относительно DATA_DIR)."""

    __tablename__ = "result_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("results.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    relative_path: Mapped[str] = mapped_column(String(512))
    media_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)

    result: Mapped[Result] = relationship(back_populates="files")
