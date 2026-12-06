from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from sudoku.board import CELLS, EMPTY, Board
from sudoku.csp import DIGITS, PEERS, SudokuCSP
from sudoku.inference import Trail, restore_domains
from sudoku.solvers.base import SolveResult
from sudoku.solvers.config import NO_INFERENCE, SolverConfig, search_parts
from sudoku.solvers.csp_search import DomainSearch

ASSIGN = "assign"
FAIL = "fail"
BACKTRACK = "backtrack"
DOMAINS = "domains"
GRID = "grid"
DEFAULT_MAX_EVENTS = 500
CLOCK_INTERVAL = 256

Event = dict[str, object]


@dataclass(frozen=True)
class Trace:
    mode: str
    initial: tuple[tuple[int, ...], ...]
    events: tuple[Event, ...]
    total_events: int
    timed_out: bool
    result: SolveResult

    @property
    def truncated(self) -> bool:
        return self.total_events > len(self.events)


class _OutOfTime(Exception):
    pass


class _Recorder:
    def __init__(self, max_events: int, time_limit: float | None) -> None:
        if max_events < 0:
            raise ValueError("max_events deve ser >= 0.")
        self.max_events = max_events
        self.events: list[Event] = []
        self.total = 0
        self.deadline = None if time_limit is None else perf_counter() + time_limit
        self._ticks = 0

    def keeps_next(self) -> bool:
        self.total += 1
        return len(self.events) < self.max_events

    def tick(self) -> None:
        self._ticks += 1
        if (
            self.deadline is not None
            and self._ticks % CLOCK_INTERVAL == 0
            and perf_counter() > self.deadline
        ):
            raise _OutOfTime


class _TracingSearch(DomainSearch):
    def __init__(self, csp: SudokuCSP, config: SolverConfig, recorder: _Recorder) -> None:
        parts = search_parts(config)
        super().__init__(
            csp,
            parts.inference,
            parts.select_cell,
            parts.order_values,
            start_from_all_cells=parts.start_from_all_cells,
        )
        self.recorder = recorder
        self.to_fill = len(self.unassigned)
        self.initial: tuple[tuple[int, ...], ...] = ()

    def run(self) -> bool:
        consistent = self.inference(self.csp, self.start, [])
        self.initial = tuple(tuple(sorted(self.csp.domains[cell])) for cell in self.csp.variables)
        return consistent and self._search()

    def _search(self) -> bool:
        if not self.unassigned:
            return True
        cell = self.select_cell(self.csp, self.unassigned)
        position = self.unassigned.index(cell)
        del self.unassigned[position]
        depth = self.to_fill - len(self.unassigned)
        options = self.order_values(self.csp, cell)
        for value in options:
            self.recorder.tick()
            trail: Trail = []
            self._assign(cell, value, trail)
            consistent = self.inference(self.csp, (cell,), trail)
            if self.recorder.keeps_next():
                self.recorder.events.append(
                    {
                        "type": ASSIGN,
                        "cell": cell,
                        "value": value,
                        "depth": depth,
                        "options": list(options),
                        "removed": [[c, v] for c, v in trail],
                    }
                )
            if not consistent:
                emptied = trail[-1][0] if trail else cell
                if self.recorder.keeps_next():
                    self.recorder.events.append(
                        {"type": FAIL, "cell": cell, "value": value, "emptied": emptied}
                    )
            elif self._search():
                return True
            restore_domains(self.csp, trail)
            self.backtracks += 1
            if self.recorder.keeps_next():
                self.recorder.events.append(
                    {"type": BACKTRACK, "cell": cell, "value": value, "depth": depth}
                )
        self.unassigned.insert(position, cell)
        return False


def _trace_domains(board: Board, config: SolverConfig, recorder: _Recorder) -> Trace:
    started = perf_counter()
    csp = SudokuCSP(board)
    search = _TracingSearch(csp, config, recorder)
    timed_out = False
    try:
        solved = search.run()
    except _OutOfTime:
        solved, timed_out = False, True
    elapsed = perf_counter() - started
    solution = None
    if solved:
        solution = "".join(str(value) for cell in csp.variables for value in csp.domains[cell])
    return Trace(
        DOMAINS,
        search.initial,
        tuple(recorder.events),
        recorder.total,
        timed_out,
        SolveResult(solution, search.nodes, search.backtracks, elapsed),
    )


class _GridSearch:
    def __init__(self, cells: list[int], recorder: _Recorder) -> None:
        self.cells = cells
        self.recorder = recorder
        self.nodes = 0
        self.backtracks = 0

    def run(self, start: int, depth: int) -> bool:
        cells = self.cells
        index = start
        while index < CELLS and cells[index] != EMPTY:
            index += 1
        if index == CELLS:
            return True
        tried = False
        for value in DIGITS:
            if any(cells[peer] == value for peer in PEERS[index]):
                continue
            self.recorder.tick()
            tried = True
            cells[index] = value
            self.nodes += 1
            if self.recorder.keeps_next():
                self.recorder.events.append(
                    {"type": ASSIGN, "cell": index, "value": value, "depth": depth + 1}
                )
            if self.run(index + 1, depth + 1):
                return True
            cells[index] = EMPTY
            self.backtracks += 1
            if self.recorder.keeps_next():
                self.recorder.events.append(
                    {"type": BACKTRACK, "cell": index, "value": value, "depth": depth + 1}
                )
        if not tried and self.recorder.keeps_next():
            self.recorder.events.append({"type": FAIL, "cell": index, "value": 0, "emptied": index})
        return False


def _candidates(cells: list[int], index: int) -> tuple[int, ...]:
    if cells[index] != EMPTY:
        return (cells[index],)
    used = {cells[peer] for peer in PEERS[index]}
    return tuple(value for value in DIGITS if value not in used)


def _trace_grid(board: Board, recorder: _Recorder) -> Trace:
    started = perf_counter()
    cells = [int(ch) for ch in board.to_string()]
    initial = tuple(_candidates(cells, index) for index in range(CELLS))
    search = _GridSearch(cells, recorder)
    timed_out = False
    try:
        solved = search.run(0, 0)
    except _OutOfTime:
        solved, timed_out = False, True
    elapsed = perf_counter() - started
    solution = "".join(map(str, cells)) if solved else None
    return Trace(
        GRID,
        initial,
        tuple(recorder.events),
        recorder.total,
        timed_out,
        SolveResult(solution, search.nodes, search.backtracks, elapsed),
    )


def trace_solve(
    grid: Board | str,
    config: SolverConfig | str,
    *,
    max_events: int = DEFAULT_MAX_EVENTS,
    time_limit: float | None = None,
) -> Trace:
    board = Board.from_string(grid) if isinstance(grid, str) else grid
    if isinstance(config, str):
        config = SolverConfig.from_name(config)
    recorder = _Recorder(max_events, time_limit)
    if config.inference == NO_INFERENCE:
        return _trace_grid(board, recorder)
    return _trace_domains(board, config, recorder)


@dataclass(frozen=True)
class TraceRunner:
    name: str
    max_events: int = DEFAULT_MAX_EVENTS
    time_limit: float | None = None

    def __call__(self, grid: str, seed: int) -> Trace:
        return trace_solve(grid, self.name, max_events=self.max_events, time_limit=self.time_limit)
