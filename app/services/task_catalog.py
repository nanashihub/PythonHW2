"""Синхронизация реестра задач с таблицей ``task_types``."""
from sqlalchemy.orm import Session

from app.repositories.task_types import TaskTypeRepository
from app.tasks import list_tasks


def sync_task_types(session: Session) -> None:
    """Записывает (или обновляет) в БД все типы задач из реестра."""
    repo = TaskTypeRepository(session)
    for task in list_tasks():
        repo.upsert(
            name=task.name,
            title=task.title,
            description=task.description,
            params_schema=task.params_model.model_json_schema(),
            result_schema=task.result_model.model_json_schema(),
        )
