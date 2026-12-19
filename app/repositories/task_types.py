"""Репозиторий типов задач."""
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TaskType


class TaskTypeRepository:
    """Доступ к таблице ``task_types``."""

    def __init__(self, session: Session) -> None:
        """Сохраняет сессию SQLAlchemy."""
        self._session = session

    def list_all(self) -> list[TaskType]:
        """Возвращает все типы задач, отсортированные по имени."""
        stmt = select(TaskType).order_by(TaskType.name)
        return list(self._session.scalars(stmt))

    def get_by_name(self, name: str) -> TaskType | None:
        """Ищет тип задачи по имени."""
        stmt = select(TaskType).where(TaskType.name == name)
        return self._session.scalars(stmt).first()

    def upsert(
        self,
        name: str,
        title: str,
        description: str,
        params_schema: dict[str, Any],
        result_schema: dict[str, Any],
    ) -> TaskType:
        """Создаёт тип задачи или обновляет существующий."""
        task_type = self.get_by_name(name)
        if task_type is None:
            task_type = TaskType(name=name)
            self._session.add(task_type)
        task_type.title = title
        task_type.description = description
        task_type.params_schema = params_schema
        task_type.result_schema = result_schema
        self._session.flush()
        return task_type
