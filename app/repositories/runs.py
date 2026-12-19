"""Репозиторий запусков задач."""
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Run, RunStatus, utcnow


class RunRepository:
    """Доступ к таблице ``runs``."""

    def __init__(self, session: Session) -> None:
        """Сохраняет сессию SQLAlchemy."""
        self._session = session

    @staticmethod
    def _base_query():
        """Базовый запрос с подгрузкой типа задачи и результата."""
        return select(Run).options(
            joinedload(Run.task_type), joinedload(Run.result)
        )

    def create(
        self, user_id: int, task_type_id: int, params: dict[str, Any]
    ) -> Run:
        """Создаёт запуск в статусе ``pending``."""
        run = Run(
            user_id=user_id,
            task_type_id=task_type_id,
            params=params,
            status=RunStatus.PENDING,
        )
        self._session.add(run)
        self._session.flush()
        self._session.refresh(run, ["task_type"])
        return run

    def get(self, run_id: int) -> Run | None:
        """Возвращает запуск по id (без проверки владельца)."""
        stmt = self._base_query().where(Run.id == run_id)
        return self._session.scalars(stmt).unique().first()

    def get_for_user(self, run_id: int, user_id: int) -> Run | None:
        """Возвращает запуск, только если он принадлежит пользователю."""
        stmt = self._base_query().where(
            Run.id == run_id, Run.user_id == user_id
        )
        return self._session.scalars(stmt).unique().first()

    def list_for_user(
        self,
        user_id: int,
        status: RunStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Run]:
        """Список запусков пользователя (новые сначала)."""
        stmt = self._base_query().where(Run.user_id == user_id)
        if status is not None:
            stmt = stmt.where(Run.status == status)
        stmt = stmt.order_by(Run.id.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).unique())

    def mark_running(self, run: Run) -> None:
        """Переводит запуск в статус ``running``."""
        run.status = RunStatus.RUNNING
        run.started_at = utcnow()

    def update_progress(self, run: Run, progress: float) -> None:
        """Обновляет прогресс выполнения (0..1)."""
        run.progress = max(0.0, min(1.0, progress))

    def mark_succeeded(self, run: Run) -> None:
        """Переводит запуск в статус ``succeeded``."""
        run.status = RunStatus.SUCCEEDED
        run.progress = 1.0
        run.finished_at = utcnow()

    def mark_failed(self, run: Run, error: str) -> None:
        """Переводит запуск в статус ``failed`` с описанием ошибки."""
        run.status = RunStatus.FAILED
        run.error = error
        run.finished_at = utcnow()

    def fail_unfinished(self, reason: str) -> int:
        """Помечает все незавершённые запуски как ошибочные."""
        stmt = select(Run).where(
            Run.status.in_([RunStatus.PENDING, RunStatus.RUNNING])
        )
        runs = list(self._session.scalars(stmt))
        for run in runs:
            self.mark_failed(run, reason)
        return len(runs)
