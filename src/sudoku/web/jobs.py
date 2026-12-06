from __future__ import annotations

import re
import threading
import uuid
from collections import deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from sudoku.benchmark.algorithms import Runner, select_algorithms
from sudoku.benchmark.runner import (
    ERROR,
    SOLVED,
    TIMEOUT,
    UNSOLVED,
    Row,
    build_metadata,
    run_benchmark,
    write_metadata,
    write_rows,
)
from sudoku.benchmark.worker import Worker
from sudoku.datasets import LoadedDataset, Puzzle, count_clues, load_dataset
from sudoku.web.service import (
    BusyError,
    MeasurementLock,
    WorkerLike,
    build_runner,
    check_timeout,
    normalize_grid,
)

RUNNING = "running"
DONE = "done"
CANCELLED = "cancelled"
FAILED = "failed"
COMPARE = "compare"
BENCHMARK = "benchmark"
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
LOG_SIZE = 60

FigureMaker = Callable[[Path, Path], list[Path]]


class StopRun(Exception):
    pass


@dataclass
class Job:
    kind: str
    total: int
    algorithms: list[str]
    parameters: dict[str, object]
    name: str | None = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = RUNNING
    done: int = 0
    counts: dict[str, int] = field(
        default_factory=lambda: {SOLVED: 0, TIMEOUT: 0, UNSOLVED: 0, ERROR: 0}
    )
    per_algorithm: dict[str, dict[str, int]] = field(default_factory=dict)
    log: deque[dict[str, object]] = field(default_factory=lambda: deque(maxlen=LOG_SIZE))
    rows: list[Row] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime | None = None
    error: str | None = None
    figures: list[str] = field(default_factory=list)
    figures_error: str | None = None
    cancel_requested: bool = False
    _clock: float = field(default_factory=perf_counter)
    _elapsed: float | None = None

    def add(self, row: Row) -> None:
        self.done += 1
        status = str(row["status"])
        self.counts[status] = self.counts.get(status, 0) + 1
        algorithm = str(row["algorithm"])
        stats = self.per_algorithm.setdefault(
            algorithm, {"done": 0, SOLVED: 0, TIMEOUT: 0, UNSOLVED: 0, ERROR: 0}
        )
        stats["done"] += 1
        stats[status] = stats.get(status, 0) + 1
        self.log.append(
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "dataset": row["dataset"],
                "puzzle_id": row["puzzle_id"],
                "difficulty": row["difficulty"],
                "algorithm": algorithm,
                "status": status,
                "elapsed": row["elapsed"],
                "nodes": row["nodes"],
                "timeout_limit": row["timeout_limit"],
            }
        )
        if self.kind == COMPARE:
            self.rows.append(row)

    def finish(self, status: str, error: str | None = None) -> None:
        self.status = status
        self.error = error
        self.finished_at = datetime.now()
        self._elapsed = perf_counter() - self._clock

    @property
    def elapsed(self) -> float:
        return self._elapsed if self._elapsed is not None else perf_counter() - self._clock

    def snapshot(self) -> dict[str, object]:
        remaining = None
        if self.status == RUNNING and self.done:
            remaining = self.elapsed / self.done * (self.total - self.done)
        data: dict[str, object] = {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "status": self.status,
            "total": self.total,
            "done": self.done,
            "counts": self.counts,
            "per_algorithm": [
                {"algorithm": name, **self.per_algorithm.get(name, {"done": 0})}
                for name in self.algorithms
            ],
            "per_algorithm_total": self.total // max(len(self.algorithms), 1),
            "log": list(self.log),
            "parameters": self.parameters,
            "started_at": self.started_at.isoformat(timespec="seconds"),
            "finished_at": self.finished_at.isoformat(timespec="seconds")
            if self.finished_at
            else None,
            "elapsed": self.elapsed,
            "remaining": remaining,
            "cancel_requested": self.cancel_requested,
            "error": self.error,
            "figures": self.figures,
            "figures_error": self.figures_error,
        }
        if self.kind == COMPARE:
            data["comparison"] = summarize_comparison(self.rows, self.algorithms)
        return data


def _median(values: Sequence[float]) -> float | None:
    return float(median(values)) if values else None


def summarize_comparison(rows: Sequence[Row], algorithms: Sequence[str]) -> list[dict[str, object]]:
    summary = []
    for name in algorithms:
        group = [row for row in rows if row["algorithm"] == name]
        if not group:
            summary.append({"algorithm": name, "status": "pending", "runs": 0})
            continue
        solved = [row for row in group if row["status"] == SOLVED]
        statuses = [str(row["status"]) for row in group]
        status = SOLVED if len(solved) == len(group) else next(s for s in statuses if s != SOLVED)
        numeric = [row for row in solved if row["nodes"] != ""]
        summary.append(
            {
                "algorithm": name,
                "status": status,
                "runs": len(group),
                "solved_runs": len(solved),
                "elapsed": _median([float(row["elapsed"]) for row in solved]),
                "nodes": _median([float(row["nodes"]) for row in numeric]),
                "backtracks": _median([float(row["backtracks"]) for row in numeric]),
                "iterations": _median(
                    [float(row["iterations"]) for row in solved if row["iterations"] != ""]
                ),
                "timeout_limit": group[0]["timeout_limit"],
                "error": next((row["error"] for row in group if row["error"]), None),
            }
        )
    return summary


def _limit(dataset: LoadedDataset, limit: int | None) -> LoadedDataset:
    if limit is None:
        return dataset
    return replace(dataset, puzzles=dataset.puzzles[:limit])


class RunManager:
    def __init__(
        self,
        lock: MeasurementLock,
        *,
        results_dir: Path,
        figures_dir: Path,
        data_dir: Path,
        repo_dir: Path,
        worker_factory: Callable[[], WorkerLike] = Worker,
        figure_maker: FigureMaker | None = None,
    ) -> None:
        self.lock = lock
        self.results_dir = results_dir
        self.figures_dir = figures_dir
        self.data_dir = data_dir
        self.repo_dir = repo_dir
        self.worker_factory = worker_factory
        self.figure_maker = figure_maker
        self.jobs: dict[str, Job] = {}
        self.active: Job | None = None
        self._threads: list[threading.Thread] = []

    def get(self, job_id: str) -> Job:
        if job_id not in self.jobs:
            raise KeyError(job_id)
        return self.jobs[job_id]

    def cancel(self, job_id: str) -> Job:
        job = self.get(job_id)
        if job.status == RUNNING:
            job.cancel_requested = True
        return job

    def wait(self, timeout: float | None = None) -> None:
        for thread in list(self._threads):
            thread.join(timeout)

    def _algorithms(
        self, names: Sequence[str], max_iterations: int | None, max_restarts: int | None
    ) -> dict[str, Runner]:
        if not names:
            raise ValueError("escolha pelo menos um algoritmo.")
        selected = select_algorithms(list(names))
        return {name: build_runner(name, max_iterations, max_restarts) for name in selected}

    def _start(self, job: Job, target: Callable[[], None]) -> Job:
        self.lock.acquire("um benchmark" if job.kind == BENCHMARK else "uma comparação")
        self.jobs[job.id] = job
        self.active = job

        def body() -> None:
            try:
                target()
                if job.status == RUNNING:
                    job.finish(CANCELLED if job.cancel_requested else DONE)
            except StopRun:
                job.finish(CANCELLED)
            except Exception as error:
                job.finish(FAILED, f"{type(error).__name__}: {error}")
            finally:
                self.active = None
                self.lock.release()

        thread = threading.Thread(target=body, name=f"run-{job.id}", daemon=True)
        self._threads.append(thread)
        thread.start()
        return job

    def _consume(self, job: Job, rows: Iterator[Row]) -> None:
        try:
            for row in rows:
                job.add(row)
                if job.cancel_requested:
                    raise StopRun
        finally:
            close = getattr(rows, "close", None)
            if close is not None:
                close()

    def start_compare(
        self,
        grid: str,
        algorithms: Sequence[str],
        *,
        timeout: float,
        repeat: int = 1,
        seed: int = 0,
        label: str | None = None,
        max_iterations: int | None = None,
        max_restarts: int | None = None,
    ) -> Job:
        grid = normalize_grid(grid)
        timeout = check_timeout(timeout)
        if not 1 <= repeat <= 20:
            raise ValueError("as repetições devem ficar entre 1 e 20.")
        runners = self._algorithms(algorithms, max_iterations, max_restarts)
        puzzle = Puzzle("interface", label or "puzzle", grid, "-")
        dataset = LoadedDataset("interface", (puzzle,), ())
        job = Job(
            COMPARE,
            total=len(runners) * repeat,
            algorithms=list(runners),
            parameters={
                "timeout": timeout,
                "repeat": repeat,
                "seed": seed,
                "grid": grid,
                "label": label,
                "clues": count_clues(grid),
            },
        )

        def target() -> None:
            stream = run_benchmark(
                [dataset],
                runners,
                timeout=timeout,
                repeat=repeat,
                seed=seed,
                worker_factory=self.worker_factory,
            )
            self._consume(job, stream)

        return self._start(job, target)

    def start_benchmark(
        self,
        *,
        datasets: Sequence[str],
        algorithms: Sequence[str],
        timeout: float,
        repeat: int = 1,
        seed: int = 0,
        limit: int | None = None,
        name: str | None = None,
    ) -> Job:
        timeout = check_timeout(timeout)
        if not 1 <= repeat <= 20:
            raise ValueError("as repetições devem ficar entre 1 e 20.")
        if limit is not None and limit < 1:
            raise ValueError("o número de puzzles por conjunto deve ser pelo menos 1.")
        if not datasets:
            raise ValueError("escolha pelo menos um conjunto.")
        runners = self._algorithms(algorithms, None, None)
        loaded = [_limit(load_dataset(item, self.data_dir), limit) for item in datasets]
        started = datetime.now()
        name = name or f"benchmark-{started:%Y%m%d-%H%M%S}"
        if not NAME_PATTERN.match(name):
            raise ValueError("o nome da rodada usa só letras, números, ponto, hífen e sublinhado.")
        csv_path = self.results_dir / f"{name}.csv"
        json_path = self.results_dir / f"{name}.json"
        if csv_path.exists() or json_path.exists():
            raise FileExistsError(f"já existe uma rodada chamada {name!r}.")
        total = sum(len(d.puzzles) for d in loaded) * len(runners) * repeat
        job = Job(
            BENCHMARK,
            total=total,
            algorithms=list(runners),
            name=name,
            parameters={
                "timeout": timeout,
                "repeat": repeat,
                "seed": seed,
                "limit": limit,
                "datasets": [d.name for d in loaded],
            },
        )

        def target() -> None:
            self.results_dir.mkdir(parents=True, exist_ok=True)
            count = 0
            try:
                with csv_path.open("w", encoding="utf-8", newline="") as file:
                    stream = run_benchmark(
                        loaded,
                        runners,
                        timeout=timeout,
                        repeat=repeat,
                        seed=seed,
                        worker_factory=self.worker_factory,
                    )
                    try:
                        for row in write_rows(stream, file):
                            count += 1
                            job.add(row)
                            if job.cancel_requested:
                                break
                    finally:
                        stream.close()
            finally:
                metadata = build_metadata(
                    loaded,
                    runners,
                    timeout=timeout,
                    repeat=repeat,
                    seed=seed,
                    started=started,
                    finished=datetime.now(),
                    repo=self.repo_dir,
                    rows=count,
                )
                metadata["interface"] = {"cancelled": job.cancel_requested, "planned": total}
                write_metadata(metadata, json_path)
            if job.cancel_requested:
                raise StopRun
            self._make_figures(job, csv_path)

        return self._start(job, target)

    def _make_figures(self, job: Job, csv_path: Path) -> None:
        if self.figure_maker is None or job.done == 0:
            return
        try:
            paths = self.figure_maker(csv_path, self.figures_dir / str(job.name))
        except ImportError:
            job.figures_error = "matplotlib não instalado: instale o extra experiments."
            return
        except Exception as error:
            job.figures_error = f"{type(error).__name__}: {error}"
            return
        job.figures = [path.name for path in paths if path.suffix == ".png"]


def active_label(manager: RunManager) -> Mapping[str, object] | None:
    job = manager.active
    if job is None:
        return None
    return {"id": job.id, "kind": job.kind, "name": job.name}


__all__ = ["BusyError", "Job", "RunManager", "active_label"]
