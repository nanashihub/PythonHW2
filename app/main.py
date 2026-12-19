"""Точка входа: приложение FastAPI."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.database import get_session_factory, init_db
from app.repositories.runs import RunRepository
from app.routers import auth, runs, task_types
from app.services.run_manager import RunManager
from app.services.task_catalog import sync_task_types


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Готовит БД и запускает менеджер фоновых задач."""
    init_db()
    with get_session_factory()() as session:
        sync_task_types(session)
        RunRepository(session).fail_unfinished(
            "Сервис был перезапущен до завершения запуска"
        )
        session.commit()
    manager = RunManager(get_settings().max_parallel_runs)
    manager.start()
    app.state.run_manager = manager
    yield
    manager.shutdown()


app = FastAPI(
    title="Task Runner Backend",
    description="Запуск длительных вычислительных задач в фоне.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(auth.router)
app.include_router(task_types.router)
app.include_router(runs.router)


@app.get("/health", tags=["service"])
def health() -> dict[str, str]:
    """Проверка работоспособности сервиса."""
    return {"status": "ok"}
