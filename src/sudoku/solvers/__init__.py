"""Solvers de Sudoku.

SOLVERS mapeia o nome de cada algoritmo disponível à sua função. A linha de
comando e os experimentos usam esse dicionário, então um solver novo só precisa
ser registrado aqui.
"""

from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult

SOLVERS: dict[str, Solver] = {
    "backtracking": solve_backtracking,
}

__all__ = ["SOLVERS", "SolveResult", "Solver", "solve_backtracking"]
