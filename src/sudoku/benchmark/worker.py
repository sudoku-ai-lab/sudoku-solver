from __future__ import annotations

import multiprocessing
from dataclasses import dataclass
from multiprocessing.connection import Connection
from multiprocessing.context import SpawnProcess

from sudoku.benchmark.algorithms import Runner
from sudoku.benchmark.ortools_solver import has_ortools, solve_ortools
from sudoku.solvers import SOLVERS, SolveResult, solve_min_conflicts

WARM_UP_SOLUTION = (
    "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
)
WARM_UP_GRID = "0" + WARM_UP_SOLUTION[1:40] + "0" + WARM_UP_SOLUTION[41:80] + "0"


@dataclass(frozen=True)
class Outcome:
    result: SolveResult | None = None
    error: str | None = None
    timed_out: bool = False


def _warm_up() -> None:
    for solver in SOLVERS.values():
        solver(WARM_UP_GRID)
    solve_min_conflicts(WARM_UP_GRID, seed=0)
    if has_ortools():
        solve_ortools(WARM_UP_GRID, seed=0)


def _serve(connection: Connection) -> None:
    _warm_up()
    connection.send("ready")
    while True:
        task = connection.recv()
        if task is None:
            break
        runner, grid, seed = task
        try:
            connection.send(("ok", runner(grid, seed)))
        except Exception as error:
            connection.send(("error", f"{type(error).__name__}: {error}"))


class Worker:
    def __init__(self) -> None:
        self._context = multiprocessing.get_context("spawn")
        self._process: SpawnProcess | None = None
        self._connection: Connection | None = None
        self.restarts = 0

    def __enter__(self) -> Worker:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _start(self) -> Connection:
        parent, child = self._context.Pipe()
        process = self._context.Process(target=_serve, args=(child,), daemon=True)
        process.start()
        child.close()
        if parent.recv() != "ready":
            raise RuntimeError("o processo de trabalho não iniciou.")
        self._process, self._connection = process, parent
        return parent

    def _kill(self) -> None:
        if self._process is not None:
            self._process.kill()
            self._process.join()
        if self._connection is not None:
            self._connection.close()
        self._process = self._connection = None

    def run(self, runner: Runner, grid: str, seed: int, timeout: float) -> Outcome:
        if self._process is not None and not self._process.is_alive():
            self._kill()
        connection = self._connection or self._start()
        connection.send((runner, grid, seed))
        if not connection.poll(timeout):
            self._kill()
            self.restarts += 1
            return Outcome(timed_out=True)
        try:
            status, payload = connection.recv()
        except EOFError:
            self._kill()
            self.restarts += 1
            return Outcome(error="o processo de trabalho terminou sem resposta.")
        if status == "ok":
            return Outcome(result=payload)
        return Outcome(error=payload)

    def close(self) -> None:
        if self._connection is not None and self._process is not None:
            try:
                self._connection.send(None)
            except OSError:
                pass
            self._process.join(timeout=5)
        self._kill()
