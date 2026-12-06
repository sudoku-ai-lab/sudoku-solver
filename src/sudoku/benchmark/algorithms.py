from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sudoku.solvers import SOLVERS, SolveResult, solve_min_conflicts
from sudoku.solvers.min_conflicts import DEFAULT_MAX_ITERATIONS, DEFAULT_RESTARTS

MIN_CONFLICTS = "min-conflicts"

Runner = Callable[[str, int], SolveResult]


@dataclass(frozen=True)
class CspRunner:
    name: str

    def __call__(self, grid: str, seed: int) -> SolveResult:
        return SOLVERS[self.name](grid)


@dataclass(frozen=True)
class MinConflictsRunner:
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    max_restarts: int = DEFAULT_RESTARTS

    def __call__(self, grid: str, seed: int) -> SolveResult:
        return solve_min_conflicts(
            grid,
            max_iterations=self.max_iterations,
            max_restarts=self.max_restarts,
            seed=seed,
        )


def default_algorithms() -> dict[str, Runner]:
    algorithms: dict[str, Runner] = {name: CspRunner(name) for name in SOLVERS}
    algorithms[MIN_CONFLICTS] = MinConflictsRunner()
    return algorithms


def select_algorithms(names: list[str] | None = None) -> dict[str, Runner]:
    available = default_algorithms()
    if not names or names == ["all"]:
        return available
    unknown = [name for name in names if name not in available]
    if unknown:
        options = ", ".join(available)
        raise ValueError(f"algoritmo desconhecido: {', '.join(unknown)}; use: all, {options}.")
    return {name: available[name] for name in names}
