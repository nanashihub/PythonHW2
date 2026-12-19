"""Базовые классы задач: контракт «схема параметров, решатель, схема
результата»."""
import time
from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath
from typing import Any, Callable, ClassVar

from pydantic import BaseModel


class TaskContext:
    """Контекст выполнения: сохранение файлов и отчёт о прогрессе."""

    def __init__(
        self,
        output_dir: Path,
        relative_dir: str,
        progress_callback: Callable[[float], None] | None = None,
        min_interval: float = 0.5,
    ) -> None:
        """Запоминает папку результатов и функцию отчёта о прогрессе."""
        self.output_dir = output_dir
        self.relative_dir = relative_dir
        self.files: list[dict[str, Any]] = []
        self._callback = progress_callback
        self._min_interval = min_interval
        self._last_report = 0.0

    def report_progress(self, fraction: float) -> None:
        """Сообщает долю выполненной работы (не чаще заданного интервала)."""
        now = time.monotonic()
        if self._callback and now - self._last_report >= self._min_interval:
            self._last_report = now
            self._callback(max(0.0, min(1.0, fraction)))

    def save_file(
        self, name: str, content: str | bytes, media_type: str
    ) -> None:
        """Записывает файл результата и запоминает его описание."""
        safe_name = Path(name).name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / safe_name
        data = content.encode("utf-8") if isinstance(content, str) else content
        path.write_bytes(data)
        self.files.append(
            {
                "name": safe_name,
                "relative_path": str(
                    PurePosixPath(self.relative_dir) / safe_name
                ),
                "media_type": media_type,
                "size_bytes": len(data),
            }
        )


class BaseTask(ABC):
    """Тип задачи: схема параметров, решатель и схема результата."""

    name: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]
    params_model: ClassVar[type[BaseModel]]
    result_model: ClassVar[type[BaseModel]]

    @abstractmethod
    def run(self, params: Any, ctx: TaskContext) -> BaseModel:
        """Решатель: выполняет вычисления и возвращает результат."""
