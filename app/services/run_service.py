"""Бизнес-логика запусков: создание и формирование результатов."""
import json
from pathlib import Path

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ResultFile, Run, RunStatus, User
from app.repositories.runs import RunRepository
from app.repositories.task_types import TaskTypeRepository
from app.schemas import FileOut, ResultOut
from app.services.run_manager import RunManager
from app.tasks import get_task


def create_run(
    session: Session,
    manager: RunManager,
    user: User,
    task_name: str,
    params: dict,
) -> Run:
    """Проверяет параметры, создаёт запуск и ставит его в очередь."""
    task = get_task(task_name)
    task_type = TaskTypeRepository(session).get_by_name(task_name)
    if task is None or task_type is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Неизвестный тип задачи: {task_name}"
        )
    try:
        validated = task.params_model.model_validate(params)
    except ValidationError as exc:
        raise HTTPException(
            422,
            json.loads(exc.json(include_url=False, include_context=False)),
        ) from exc
    run = RunRepository(session).create(
        user_id=user.id,
        task_type_id=task_type.id,
        params=validated.model_dump(mode="json"),
    )
    session.commit()  # запись должна быть видна процессу-исполнителю
    manager.submit(run.id)
    return run


def build_result(run: Run) -> ResultOut:
    """Формирует ответ с результатом (или ошибкой) завершённого запуска."""
    if run.status in (RunStatus.PENDING, RunStatus.RUNNING):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Запуск ещё не завершён (статус: {run.status.value})",
        )
    if run.status == RunStatus.FAILED or run.result is None:
        return ResultOut(run_id=run.id, status=run.status, error=run.error)
    files = [
        FileOut(
            id=item.id,
            name=item.name,
            media_type=item.media_type,
            size_bytes=item.size_bytes,
            path=item.relative_path,
            download_url=f"/runs/{run.id}/files/{item.id}",
        )
        for item in run.result.files
    ]
    return ResultOut(
        run_id=run.id, status=run.status, data=run.result.data, files=files
    )


def resolve_file_path(file: ResultFile) -> Path:
    """Возвращает путь к файлу, не выходящий за пределы папки данных."""
    data_dir = get_settings().data_dir
    path = (data_dir / file.relative_path).resolve()
    if not path.is_relative_to(data_dir) or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Файл не найден")
    return path
