
"""Interface comum dos solvers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sudoku.board import Board


@dataclass(frozen=True)
class SolveResult:
    """Resultado de uma execução de solver."""

    solution: str | None
    nodes: int
    backtracks: int
    elapsed: float

    # Métricas adicionais utilizadas pelo Min-Conflicts.
    iterations: int | None = None
    initial_conflicts: int | None = None
    final_conflicts: int | None = None

    @property
    def success(self) -> bool:
        """True se o solver encontrou uma solução."""
        return self.solution is not None

    def metrics(self) -> dict[str, float | int | bool]:
        """Retorna as métricas da execução."""
        result: dict[str, float | int | bool] = {
            "success": self.success,
            "nodes": self.nodes,
            "backtracks": self.backtracks,
            "elapsed": self.elapsed,
        }

        if self.iterations is not None:
            result["iterations"] = self.iterations

        if self.initial_conflicts is not None:
            result["initial_conflicts"] = self.initial_conflicts

        if self.final_conflicts is not None:
            result["final_conflicts"] = self.final_conflicts

        return result


Solver = Callable[[Board | str], SolveResult]
