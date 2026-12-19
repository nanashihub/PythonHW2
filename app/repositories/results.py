"""Репозиторий результатов запусков."""
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Result, ResultFile


class ResultRepository:
    """Доступ к таблицам ``results`` и ``result_files``."""

    def __init__(self, session: Session) -> None:
        """Сохраняет сессию SQLAlchemy."""
        self._session = session

    def create(
        self,
        run_id: int,
        data: dict[str, Any],
        files: list[dict[str, Any]],
    ) -> Result:
        """Сохраняет результат запуска и описания его файлов."""
        result = Result(run_id=run_id, data=data)
        result.files = [ResultFile(**file_info) for file_info in files]
        self._session.add(result)
        self._session.flush()
        return result

    def get_file(self, run_id: int, file_id: int) -> ResultFile | None:
        """Возвращает файл результата данного запуска."""
        stmt = (
            select(ResultFile)
            .join(Result, Result.id == ResultFile.result_id)
            .where(Result.run_id == run_id, ResultFile.id == file_id)
        )
        return self._session.scalars(stmt).first()
