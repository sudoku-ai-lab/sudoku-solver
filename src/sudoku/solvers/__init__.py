"""Solvers de Sudoku.

SOLVERS mapeia o nome de cada algoritmo disponível à sua função. A linha de
comando e os experimentos usam esse dicionário, então um solver novo só precisa
ser registrado aqui.
"""

from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult
from sudoku.solvers.csp_search import (
    solve_ac3,
    solve_ac3_mrv,
    solve_ac3_mrv_lcv,
    solve_forward_checking,
    solve_forward_checking_mrv,
    solve_forward_checking_mrv_lcv,
)

SOLVERS: dict[str, Solver] = {
    "backtracking": solve_backtracking,
    "forward-checking": solve_forward_checking,
    "ac3": solve_ac3,
    "forward-checking-mrv": solve_forward_checking_mrv,
    "ac3-mrv": solve_ac3_mrv,
    "forward-checking-mrv-lcv": solve_forward_checking_mrv_lcv,
    "ac3-mrv-lcv": solve_ac3_mrv_lcv,
}

__all__ = [
    "SOLVERS",
    "SolveResult",
    "Solver",
    "solve_ac3",
    "solve_ac3_mrv",
    "solve_ac3_mrv_lcv",
    "solve_backtracking",
    "solve_forward_checking",
    "solve_forward_checking_mrv",
    "solve_forward_checking_mrv_lcv",
]
