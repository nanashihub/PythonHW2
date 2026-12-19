"""Код, исполняемый в отдельном процессе: выполнение одного запуска."""
import traceback

from app.config import get_settings
from app.database import get_session_factory
from app.repositories.results import ResultRepository
from app.repositories.runs import RunRepository
from app.tasks import get_task
from app.tasks.base import TaskContext


def execute_run(run_id: int) -> None:
    """Выполняет запуск ``run_id`` и записывает результат или ошибку в БД."""
    settings = get_settings()
    with get_session_factory()() as session:
        runs = RunRepository(session)
        run = runs.get(run_id)
        if run is None:
            return
        runs.mark_running(run)
        session.commit()

        def on_progress(fraction: float) -> None:
            """Сохраняет прогресс выполнения в БД."""
            runs.update_progress(run, fraction)
            session.commit()

        try:
            task = get_task(run.task_type.name)
            if task is None:
                raise LookupError(f"Неизвестная задача: {run.task_type.name}")
            params = task.params_model.model_validate(run.params)
            ctx = TaskContext(
                output_dir=settings.results_dir / str(run_id),
                relative_dir=f"results/{run_id}",
                progress_callback=on_progress,
            )
            raw = task.run(params, ctx)
            result = task.result_model.model_validate(raw)
            ResultRepository(session).create(
                run_id=run_id,
                data=result.model_dump(mode="json"),
                files=ctx.files,
            )
            runs.mark_succeeded(run)
        except Exception as exc:  # noqa: BLE001 - любая ошибка задачи
            session.rollback()
            run = runs.get(run_id)
            message = f"{type(exc).__name__}: {exc}"
            runs.mark_failed(run, f"{message}\n{traceback.format_exc()}")
        session.commit()
