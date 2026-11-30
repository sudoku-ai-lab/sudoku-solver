"""Testes do registro dos solvers (tarefa #6)."""

from sudoku.solvers import SOLVERS, SolveResult, solve_backtracking

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"


def test_backtracking_is_registered():
    assert SOLVERS["backtracking"] is solve_backtracking


def test_registered_solvers_return_solve_results():
    for solver in SOLVERS.values():
        assert isinstance(solver(PUZZLE), SolveResult)
