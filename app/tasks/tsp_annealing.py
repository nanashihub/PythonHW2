"""Задача коммивояжёра: метод имитации отжига (2-opt)."""
import math
import random
import time

from pydantic import BaseModel, Field

from app.tasks.base import BaseTask, TaskContext


class TspParams(BaseModel):
    """Параметры задачи «tsp_annealing»."""

    n_cities: int = Field(
        default=150, ge=5, le=500, description="Число городов."
    )
    iterations: int = Field(
        default=20_000_000,
        ge=10_000,
        le=200_000_000,
        description="Число итераций имитации отжига.",
    )
    seed: int = Field(default=42, description="Начальное значение ГСЧ.")


class TspResult(BaseModel):
    """Результат задачи «tsp_annealing»."""

    n_cities: int
    iterations: int
    initial_length: float = Field(description="Длина случайного маршрута.")
    best_length: float = Field(description="Длина лучшего найденного пути.")
    improvement_percent: float = Field(description="Сокращение длины, %.")
    elapsed_seconds: float
    tour: list[int] = Field(description="Порядок обхода городов.")


def tour_length(tour: list[int], dist: list[list[float]]) -> float:
    """Длина замкнутого маршрута по матрице расстояний."""
    return sum(dist[tour[i - 1]][tour[i]] for i in range(len(tour)))


def build_svg(coords: list[tuple[float, float]], tour: list[int]) -> str:
    """Рисует маршрут в виде SVG (без внешних зависимостей)."""
    points = " ".join(f"{coords[c][0]:.1f},{coords[c][1]:.1f}" for c in tour)
    first = coords[tour[0]]
    points += f" {first[0]:.1f},{first[1]:.1f}"
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#d62728"/>'
        for x, y in coords
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 1040 1040"'
        ' width="600" height="600"><rect x="-20" y="-20" width="1040" '
        'height="1040" fill="white"/>'
        f'<polyline points="{points}" fill="none" stroke="#1f77b4" '
        f'stroke-width="1.2"/>{dots}</svg>'
    )


class TspAnnealingTask(BaseTask):
    """Ищет короткий маршрут коммивояжёра имитацией отжига."""

    name = "tsp_annealing"
    title = "Коммивояжёр (имитация отжига)"
    description = (
        "Строит короткий замкнутый маршрут через случайные города методом "
        "имитации отжига с ходами 2-opt. Результат: длина пути, порядок "
        "обхода, файлы tour.svg и tour.csv. Выполняется несколько секунд."
    )
    params_model = TspParams
    result_model = TspResult

    def run(self, params: TspParams, ctx: TaskContext) -> TspResult:
        """Выполняет имитацию отжига и сохраняет файлы маршрута."""
        started = time.perf_counter()
        rng = random.Random(params.seed)
        n = params.n_cities
        coords = [(rng.random() * 1000, rng.random() * 1000) for _ in range(n)]
        dist = [
            [math.hypot(ax - bx, ay - by) for bx, by in coords]
            for ax, ay in coords
        ]
        tour = list(range(n))
        rng.shuffle(tour)
        length = tour_length(tour, dist)
        initial = length
        best_tour, best_length = tour[:], length

        total = params.iterations
        t_start = initial / n * 0.5
        t_end = t_start * 1e-4
        cooling = (t_end / t_start) ** (1.0 / total)
        temperature = t_start
        rand = rng.random
        exp = math.exp
        block = 20_000

        for it in range(total):
            i = int(rand() * (n - 1))
            j = i + 1 + int(rand() * (n - 1 - i))
            a, b = tour[i - 1], tour[i]
            c, d = tour[j], tour[(j + 1) % n]
            delta = dist[a][c] + dist[b][d] - dist[a][b] - dist[c][d]
            if delta < 0 or rand() < exp(-delta / temperature):
                tour[i:j + 1] = tour[i:j + 1][::-1]
                length += delta
                if length < best_length - 1e-9:
                    best_length = length
                    best_tour = tour[:]
            temperature *= cooling
            if it % block == 0:
                ctx.report_progress(it / total)

        best_length = tour_length(best_tour, dist)
        csv_lines = ["order,city,x,y"] + [
            f"{k},{c},{coords[c][0]:.2f},{coords[c][1]:.2f}"
            for k, c in enumerate(best_tour)
        ]
        ctx.save_file("tour.csv", "\n".join(csv_lines) + "\n", "text/csv")
        svg = build_svg(coords, best_tour)
        ctx.save_file("tour.svg", svg, "image/svg+xml")
        return TspResult(
            n_cities=n,
            iterations=total,
            initial_length=round(initial, 2),
            best_length=round(best_length, 2),
            improvement_percent=round((1 - best_length / initial) * 100, 2),
            elapsed_seconds=round(time.perf_counter() - started, 3),
            tour=best_tour,
        )
