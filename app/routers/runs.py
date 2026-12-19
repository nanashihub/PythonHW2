"""Маршруты запусков задач, результатов и файлов."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, get_run_manager
from app.models import Run, RunStatus, User
from app.repositories.results import ResultRepository
from app.repositories.runs import RunRepository
from app.schemas import ResultOut, RunCreate, RunOut
from app.services import run_service
from app.services.run_manager import RunManager

router = APIRouter(prefix="/runs", tags=["runs"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


def _own_run(session: Session, run_id: int, user: User) -> Run:
    """Возвращает запуск пользователя или отвечает 404."""
    run = RunRepository(session).get_for_user(run_id, user.id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Запуск не найден")
    return run


@router.post(
    "", response_model=RunOut, status_code=status.HTTP_202_ACCEPTED
)
def create_run(
    body: RunCreate,
    user: CurrentUser,
    session: DbSession,
    manager: Annotated[RunManager, Depends(get_run_manager)],
) -> RunOut:
    """Запускает задачу в фоне и сразу возвращает идентификатор запуска."""
    run = run_service.create_run(
        session, manager, user, body.task_type, body.params
    )
    return RunOut.model_validate(run)


@router.get("", response_model=list[RunOut])
def list_runs(
    user: CurrentUser,
    session: DbSession,
    status_filter: Annotated[RunStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[RunOut]:
    """Список запусков текущего пользователя (с фильтром по статусу)."""
    runs = RunRepository(session).list_for_user(
        user.id, status_filter, limit, offset
    )
    return [RunOut.model_validate(run) for run in runs]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: int, user: CurrentUser, session: DbSession) -> RunOut:
    """Статус и параметры запуска."""
    return RunOut.model_validate(_own_run(session, run_id, user))


@router.get("/{run_id}/result", response_model=ResultOut)
def get_result(
    run_id: int, user: CurrentUser, session: DbSession
) -> ResultOut:
    """Результат завершённого запуска или описание ошибки."""
    return run_service.build_result(_own_run(session, run_id, user))


@router.get("/{run_id}/files/{file_id}")
def download_file(
    run_id: int, file_id: int, user: CurrentUser, session: DbSession
) -> FileResponse:
    """Скачивание файла результата."""
    _own_run(session, run_id, user)
    file = ResultRepository(session).get_file(run_id, file_id)
    if file is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Файл не найден")
    return FileResponse(
        run_service.resolve_file_path(file),
        media_type=file.media_type,
        filename=file.name,
    )
