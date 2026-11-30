"""Solvers de Sudoku."""

from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult

__all__ = ["SolveResult", "Solver", "solve_backtracking"]
