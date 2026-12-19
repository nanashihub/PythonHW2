"""Реестр доступных типов задач."""
from app.tasks.base import BaseTask
from app.tasks.busy_wait import BusyWaitTask
from app.tasks.tsp_annealing import TspAnnealingTask

_TASKS: dict[str, BaseTask] = {
    task.name: task for task in (BusyWaitTask(), TspAnnealingTask())
}


def get_task(name: str) -> BaseTask | None:
    """Возвращает задачу по имени или ``None``."""
    return _TASKS.get(name)


def list_tasks() -> list[BaseTask]:
    """Возвращает все зарегистрированные задачи."""
    return list(_TASKS.values())
