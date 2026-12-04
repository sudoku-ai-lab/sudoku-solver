"""Interface comum dos solvers.

Todo solver recebe a grade (um Board ou uma string de 81 caracteres) e devolve
um SolveResult com a solução (ou None) e as métricas da execução. Assim os
experimentos podem tratar todos os algoritmos da mesma forma.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sudoku.board import Board


@dataclass(frozen=True)
class SolveResult:
    """Resultado de uma execução de solver.

    Atributos:
        solution: a grade resolvida como string de 81 dígitos (mesmo formato de
            Board.to_string), ou None se o puzzle não tem solução.
        nodes: nós expandidos, isto é, quantas atribuições de valor a uma casa
            a busca fez ao todo, contando as que depois foram desfeitas.
        backtracks: quantas dessas atribuições foram desfeitas (retrocessos).
        elapsed: tempo de execução, em segundos.
    """

    solution: str | None
    nodes: int
    backtracks: int
    elapsed: float

    @property
    def success(self) -> bool:
        """True se o solver encontrou uma solução."""
        return self.solution is not None

    def metrics(self) -> dict[str, float | int | bool]:
        """Métricas da execução num dicionário, no mesmo formato para todo solver.

        Chaves: success, nodes, backtracks e elapsed (segundos). Pensado para
        os experimentos gravarem uma linha por execução (CSV, DataFrame etc.).
        """
        return {
            "success": self.success,
            "nodes": self.nodes,
            "backtracks": self.backtracks,
            "elapsed": self.elapsed,
        }


# Assinatura que todo solver segue.
Solver = Callable[[Board | str], SolveResult]
