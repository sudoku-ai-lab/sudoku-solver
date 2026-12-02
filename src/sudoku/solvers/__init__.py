"""Solvers de Sudoku.

SOLVERS mapeia o nome de cada algoritmo disponível à sua função. A linha de
comando e os experimentos usam esse dicionário, então um solver novo só precisa
ser registrado aqui.
"""

from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult
from sudoku.solvers.csp_search import solve_ac3, solve_forward_checking

SOLVERS: dict[str, Solver] = {
    "backtracking": solve_backtracking,
    "forward-checking": solve_forward_checking,
    "ac3": solve_ac3,
}

__all__ = [
    "SOLVERS",
    "SolveResult",
    "Solver",
    "solve_ac3",
    "solve_backtracking",
    "solve_forward_checking",
]
