"""Тестовая задача: бесполезные вычисления заданной длительности."""
import math
import time

from pydantic import BaseModel, Field

from app.tasks.base import BaseTask, TaskContext


class BusyWaitParams(BaseModel):
    """Параметры задачи «busy_wait»."""

    duration_seconds: float = Field(
        default=10.0,
        ge=0.1,
        le=600.0,
        description="Сколько секунд выполнять бесполезные вычисления.",
    )
    fail_at_end: bool = Field(
        default=False,
        description="Завершить задачу ошибкой (проверка обработки ошибок).",
    )


class BusyWaitResult(BaseModel):
    """Результат задачи «busy_wait»."""

    requested_seconds: float = Field(description="Заказанная длительность.")
    elapsed_seconds: float = Field(description="Фактическая длительность.")
    iterations: int = Field(description="Число выполненных итераций.")
    checksum: float = Field(description="Контрольная сумма вычислений.")


class BusyWaitTask(BaseTask):
    """Нагружает процессор вычислениями в течение заданного времени."""

    name = "busy_wait"
    title = "Бесполезные вычисления"
    description = (
        "Тестовая задача: загружает процессор бессмысленными вычислениями "
        "в течение заданного числа секунд."
    )
    params_model = BusyWaitParams
    result_model = BusyWaitResult

    def run(self, params: BusyWaitParams, ctx: TaskContext) -> BusyWaitResult:
        """Считает сумму sqrt(k)*sin(k) блоками до истечения времени."""
        started = time.perf_counter()
        deadline = started + params.duration_seconds
        iterations = 0
        checksum = 0.0
        chunk = 20_000
        while time.perf_counter() < deadline:
            for k in range(1, chunk + 1):
                checksum += math.sqrt(k) * math.sin(k)
            iterations += chunk
            elapsed = time.perf_counter() - started
            ctx.report_progress(elapsed / params.duration_seconds)
        elapsed = time.perf_counter() - started
        ctx.save_file(
            "report.txt",
            f"iterations={iterations}\nelapsed={elapsed:.3f}\n"
            f"checksum={checksum:.6f}\n",
            "text/plain",
        )
        if params.fail_at_end:
            raise RuntimeError("Запрошено искусственное завершение ошибкой")
        return BusyWaitResult(
            requested_seconds=params.duration_seconds,
            elapsed_seconds=round(elapsed, 3),
            iterations=iterations,
            checksum=round(checksum, 6),
        )
