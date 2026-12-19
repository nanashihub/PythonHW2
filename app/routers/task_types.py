"""Маршруты каталога типов задач."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models import User
from app.repositories.task_types import TaskTypeRepository
from app.schemas import TaskTypeOut

router = APIRouter(prefix="/task-types", tags=["task-types"])


@router.get("", response_model=list[TaskTypeOut])
def list_task_types(
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> list[TaskTypeOut]:
    """Список типов задач со схемами параметров и результатов."""
    items = TaskTypeRepository(session).list_all()
    return [TaskTypeOut.model_validate(item) for item in items]


@router.get("/{name}", response_model=TaskTypeOut)
def get_task_type(
    name: str,
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> TaskTypeOut:
    """Описание одного типа задачи."""
    item = TaskTypeRepository(session).get_by_name(name)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Тип задачи не найден")
    return TaskTypeOut.model_validate(item)
