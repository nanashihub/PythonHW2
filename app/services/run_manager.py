"""Фоновое выполнение запусков в отдельных процессах.

Каждый запуск выполняется в собственном процессе (``spawn``), поэтому
тяжёлые вычисления не блокируют ни API, ни друг друга. Одновременно
работает не более ``max_parallel`` процессов, остальные запуски ждут в
очереди (постановка в очередь мгновенна).
"""
import multiprocessing
import queue
import threading

from app.database import get_session_factory
from app.models import RunStatus
from app.repositories.runs import RunRepository
from app.services.run_worker import execute_run


class RunManager:
    """Очередь запусков и пул процессов-исполнителей."""

    def __init__(self, max_parallel: int) -> None:
        """Создаёт менеджер; поток-диспетчер запускается методом start."""
        self._max_parallel = max(1, max_parallel)
        self._queue: queue.Queue[int] = queue.Queue()
        self._active: dict[int, multiprocessing.process.BaseProcess] = {}
        self._context = multiprocessing.get_context("spawn")
        self._stop = threading.Event()
        self._wakeup = threading.Event()
        self._thread = threading.Thread(
            target=self._loop, name="run-manager", daemon=True
        )

    def start(self) -> None:
        """Запускает поток-диспетчер."""
        self._thread.start()

    def submit(self, run_id: int) -> None:
        """Ставит запуск в очередь на выполнение."""
        self._queue.put(run_id)
        self._wakeup.set()

    def shutdown(self) -> None:
        """Останавливает диспетчер и завершает работающие процессы."""
        self._stop.set()
        self._wakeup.set()
        self._thread.join(timeout=5)
        for process in self._active.values():
            if process.is_alive():
                process.terminate()
        for process in self._active.values():
            process.join(timeout=5)
        self._active.clear()

    def _loop(self) -> None:
        """Цикл диспетчера: собирает завершённые и запускает новые."""
        while not self._stop.is_set():
            self._reap_finished()
            while len(self._active) < self._max_parallel:
                try:
                    run_id = self._queue.get_nowait()
                except queue.Empty:
                    break
                process = self._context.Process(
                    target=execute_run, args=(run_id,), daemon=True
                )
                process.start()
                self._active[run_id] = process
            self._wakeup.wait(timeout=0.2)
            self._wakeup.clear()

    def _reap_finished(self) -> None:
        """Убирает завершившиеся процессы; аварийные помечает ошибочными."""
        for run_id, process in list(self._active.items()):
            if process.is_alive():
                continue
            process.join()
            del self._active[run_id]
            if process.exitcode != 0:
                self._fail_if_unfinished(
                    run_id, f"Процесс завершился с кодом {process.exitcode}"
                )

    @staticmethod
    def _fail_if_unfinished(run_id: int, reason: str) -> None:
        """Помечает запуск ошибочным, если процесс не успел записать итог."""
        with get_session_factory()() as session:
            runs = RunRepository(session)
            run = runs.get(run_id)
            if run and run.status in (RunStatus.PENDING, RunStatus.RUNNING):
                runs.mark_failed(run, reason)
                session.commit()
