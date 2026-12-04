"""Solvers de Sudoku.

Cada configuração CSP (backtracking puro, forward checking ou AC-3, com MRV e
LCV opcionais) é descrita por um SolverConfig e montada por build_solver; ver
config.py. SOLVERS mapeia o nome de cada configuração ao seu solver. A linha de
comando e os experimentos usam esse dicionário, então uma configuração nova
só precisa entrar em CONFIGS.
"""

from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult
from sudoku.solvers.config import CONFIGS, SolverConfig, build_solver, solve

SOLVERS: dict[str, Solver] = {config.name: build_solver(config) for config in CONFIGS}

# Atalhos com nome para as configurações mais usadas.
solve_forward_checking = SOLVERS["forward-checking"]
solve_ac3 = SOLVERS["ac3"]
solve_forward_checking_mrv = SOLVERS["forward-checking-mrv"]
solve_ac3_mrv = SOLVERS["ac3-mrv"]
solve_forward_checking_mrv_lcv = SOLVERS["forward-checking-mrv-lcv"]
solve_ac3_mrv_lcv = SOLVERS["ac3-mrv-lcv"]

__all__ = [
    "CONFIGS",
    "SOLVERS",
    "SolveResult",
    "Solver",
    "SolverConfig",
    "build_solver",
    "solve",
    "solve_ac3",
    "solve_ac3_mrv",
    "solve_ac3_mrv_lcv",
    "solve_backtracking",
    "solve_forward_checking",
    "solve_forward_checking_mrv",
    "solve_forward_checking_mrv_lcv",
]
