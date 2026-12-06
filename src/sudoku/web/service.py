from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sudoku.benchmark.algorithms import (
    MIN_CONFLICTS,
    ORTOOLS,
    MinConflictsRunner,
    Runner,
    select_algorithms,
)
from sudoku.benchmark.ortools_solver import has_ortools
from sudoku.benchmark.worker import Outcome, Worker
from sudoku.board import Board
from sudoku.csp import UNITS
from sudoku.datasets import CATALOG, DEFAULT_ROOT, count_clues, load_dataset
from sudoku.solvers import SOLVERS, SolveResult
from sudoku.solvers.config import NO_INFERENCE, SolverConfig
from sudoku.solvers.min_conflicts import DEFAULT_MAX_ITERATIONS, DEFAULT_RESTARTS
from sudoku.solvers.tracing import DEFAULT_MAX_EVENTS, Trace, TraceRunner

MAX_TIMEOUT = 300.0
MAX_EVENTS = 5000
TRACE_MARGIN = 5.0
SOLVED = "solved"
UNSOLVED = "unsolved"
TIMEOUT = "timeout"
ERROR = "error"


class BusyError(RuntimeError):
    pass


class WorkerLike(Protocol):
    def run(self, runner: Runner, grid: str, seed: int, timeout: float) -> Outcome: ...

    def close(self) -> None: ...


class MeasurementLock:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.label: str | None = None

    def acquire(self, label: str) -> None:
        if not self._lock.acquire(blocking=False):
            raise BusyError(f"{self.label or 'outra execução'} em andamento; aguarde terminar.")
        self.label = label

    def release(self) -> None:
        self.label = None
        self._lock.release()

    @property
    def busy(self) -> bool:
        return self._lock.locked()


def normalize_grid(grid: str) -> str:
    return Board.from_string(grid.strip()).to_string()


def check_timeout(timeout: float) -> float:
    if not 0 < timeout <= MAX_TIMEOUT:
        raise ValueError(f"o timeout deve ficar entre 0 e {MAX_TIMEOUT:g} segundos.")
    return timeout


def validation(puzzle: str, solution: str | None) -> dict[str, object]:
    if solution is None:
        return {"constraints": None, "clues_preserved": None, "units_ok": 0}
    units_ok = sum(1 for unit in UNITS if {solution[i] for i in unit} == set("123456789"))
    preserved = all(p == "0" or p == s for p, s in zip(puzzle, solution, strict=True))
    return {
        "constraints": units_ok == len(UNITS),
        "clues_preserved": preserved,
        "units_ok": units_ok,
    }


def describe_algorithm(name: str) -> dict[str, object]:
    if name == MIN_CONFLICTS:
        return {"name": name, "family": "min-conflicts", "reference": False}
    if name == ORTOOLS:
        return {"name": name, "family": "ortools", "reference": True}
    config = SolverConfig.from_name(name)
    return {
        "name": name,
        "family": "csp",
        "reference": False,
        "inference": config.inference,
        "mrv": config.mrv,
        "lcv": config.lcv,
    }


def catalog(data_dir: Path = DEFAULT_ROOT) -> dict[str, object]:
    algorithms = [describe_algorithm(name) for name in SOLVERS]
    algorithms.append(describe_algorithm(MIN_CONFLICTS))
    ortools = describe_algorithm(ORTOOLS)
    ortools["available"] = has_ortools()
    algorithms.append(ortools)
    for item in algorithms:
        item.setdefault("available", True)
    datasets = []
    for name, spec in CATALOG.items():
        try:
            loaded = load_dataset(name, data_dir)
        except (OSError, ValueError):
            datasets.append({"name": name, "available": False, "puzzles": 0, "levels": {}})
            continue
        levels: dict[str, int] = {}
        for puzzle in loaded.puzzles:
            levels[puzzle.difficulty] = levels.get(puzzle.difficulty, 0) + 1
        datasets.append(
            {
                "name": name,
                "available": True,
                "puzzles": len(loaded.puzzles),
                "levels": levels,
                "origin": spec.origin,
            }
        )
    return {
        "algorithms": algorithms,
        "datasets": datasets,
        "defaults": {
            "timeout": 10.0,
            "max_events": DEFAULT_MAX_EVENTS,
            "seed": 0,
            "max_iterations": DEFAULT_MAX_ITERATIONS,
            "max_restarts": DEFAULT_RESTARTS,
        },
        "limits": {"timeout": MAX_TIMEOUT, "max_events": MAX_EVENTS},
    }


def dataset_puzzles(name: str, data_dir: Path = DEFAULT_ROOT) -> list[dict[str, object]]:
    loaded = load_dataset(name, data_dir)
    return [
        {
            "id": puzzle.puzzle_id,
            "grid": puzzle.grid,
            "difficulty": puzzle.difficulty,
            "clues": puzzle.clues,
        }
        for puzzle in loaded.puzzles
    ]


def build_runner(name: str, max_iterations: int | None, max_restarts: int | None) -> Runner:
    runner = select_algorithms([name])[name]
    if name == MIN_CONFLICTS:
        runner = MinConflictsRunner(
            max_iterations=DEFAULT_MAX_ITERATIONS if max_iterations is None else max_iterations,
            max_restarts=DEFAULT_RESTARTS if max_restarts is None else max_restarts,
        )
    return runner


def result_payload(grid: str, name: str, timeout: float, outcome: Outcome) -> dict[str, object]:
    payload: dict[str, object] = {
        "algorithm": name,
        "grid": grid,
        "clues": count_clues(grid),
        "timeout": timeout,
        "solution": None,
        "metrics": {},
        "error": None,
    }
    if outcome.timed_out:
        payload["status"] = TIMEOUT
    elif outcome.result is None:
        payload.update(status=ERROR, error=outcome.error)
    else:
        result: SolveResult = outcome.result
        payload["metrics"] = result.metrics()
        payload["solution"] = result.solution
        check = validation(grid, result.solution)
        payload["validation"] = check
        if result.solution is None:
            payload["status"] = UNSOLVED
        elif check["constraints"] and check["clues_preserved"]:
            payload["status"] = SOLVED
        else:
            payload.update(status=ERROR, error="a solução devolvida não resolve o puzzle.")
    payload.setdefault("validation", validation(grid, None))
    return payload


def trace_payload(grid: str, name: str, timeout: float, outcome: Outcome) -> dict[str, object]:
    payload: dict[str, object] = {
        "algorithm": name,
        "grid": grid,
        "timeout": timeout,
        "events": [],
        "initial": [],
        "total_events": 0,
        "truncated": False,
        "metrics": {},
        "solution": None,
        "error": None,
    }
    if outcome.timed_out:
        payload["status"] = TIMEOUT
        return payload
    if outcome.result is None:
        payload.update(status=ERROR, error=outcome.error)
        return payload
    trace: Trace = outcome.result
    payload.update(
        mode=trace.mode,
        initial=[list(domain) for domain in trace.initial],
        events=list(trace.events),
        total_events=trace.total_events,
        truncated=trace.truncated,
        metrics=trace.result.metrics(),
        solution=trace.result.solution,
    )
    if trace.timed_out:
        payload["status"] = TIMEOUT
    elif trace.result.solution is None:
        payload["status"] = UNSOLVED
    else:
        payload["status"] = SOLVED
    return payload


@dataclass
class Lab:
    worker_factory: Callable[[], WorkerLike] = Worker
    lock: MeasurementLock | None = None

    def __post_init__(self) -> None:
        self.lock = self.lock or MeasurementLock()
        self._worker: WorkerLike | None = None

    def _get_worker(self) -> WorkerLike:
        if self._worker is None:
            self._worker = self.worker_factory()
        return self._worker

    def close(self) -> None:
        if self._worker is not None:
            self._worker.close()
            self._worker = None

    def solve(
        self,
        grid: str,
        algorithm: str,
        *,
        timeout: float,
        seed: int = 0,
        max_iterations: int | None = None,
        max_restarts: int | None = None,
    ) -> dict[str, object]:
        grid = normalize_grid(grid)
        timeout = check_timeout(timeout)
        runner = build_runner(algorithm, max_iterations, max_restarts)
        assert self.lock is not None
        self.lock.acquire("uma execução")
        try:
            outcome = self._get_worker().run(runner, grid, seed, timeout)
        finally:
            self.lock.release()
        payload = result_payload(grid, algorithm, timeout, outcome)
        payload["seed"] = seed
        return payload

    def replay(
        self, grid: str, algorithm: str, *, timeout: float, max_events: int
    ) -> dict[str, object]:
        grid = normalize_grid(grid)
        timeout = check_timeout(timeout)
        if algorithm not in SOLVERS:
            raise ValueError("o passo a passo só existe para as configurações de busca CSP.")
        if not 0 <= max_events <= MAX_EVENTS:
            raise ValueError(f"o máximo de passos gravados deve ficar entre 0 e {MAX_EVENTS}.")
        runner = TraceRunner(algorithm, max_events=max_events, time_limit=timeout)
        assert self.lock is not None
        self.lock.acquire("uma execução")
        try:
            outcome = self._get_worker().run(runner, grid, 0, timeout + TRACE_MARGIN)
        finally:
            self.lock.release()
        payload = trace_payload(grid, algorithm, timeout, outcome)
        config = SolverConfig.from_name(algorithm)
        payload["config"] = {
            "inference": config.inference,
            "mrv": config.mrv,
            "lcv": config.lcv,
            "uses_domains": config.inference != NO_INFERENCE,
        }
        return payload
