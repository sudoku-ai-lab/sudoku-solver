"""Testes do registro dos solvers (tarefa #6)."""

import pytest

from sudoku.board import Board, InvalidBoardError
from sudoku.solvers import (
    SOLVERS,
    SolveResult,
    solve_ac3,
    solve_ac3_mrv,
    solve_ac3_mrv_lcv,
    solve_backtracking,
    solve_forward_checking,
    solve_forward_checking_mrv,
    solve_forward_checking_mrv_lcv,
)
from sudoku.validation import is_valid_solution

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
KNOWN = [
    (PUZZLE, SOLUTION),
    (
        "003020600900305001001806400008102900700000008006708200002609500800203009005010300",
        "483921657967345821251876493548132976729564138136798245372689514814253769695417382",
    ),
]
EMPTY_GRID = "0" * 81
NO_SOLUTION = [
    "12345678." + "........9" + "." * 63,
    "1.345678." + "........2" + "........9" + "." * 54,
    "...456789" + "3........" + "." * 63,
]
HARD = "8..........36......7..9.2...5...7.......457.....1...3...1....68..85...1..9....4.."


@pytest.fixture(params=sorted(SOLVERS))
def solver(request):
    return SOLVERS[request.param]


def test_backtracking_is_registered():
    assert SOLVERS["backtracking"] is solve_backtracking


def test_registered_solvers_return_solve_results():
    for solver in SOLVERS.values():
        assert isinstance(solver(PUZZLE), SolveResult)


def test_forward_checking_is_registered():
    assert SOLVERS["forward-checking"] is solve_forward_checking


def test_ac3_is_registered():
    assert SOLVERS["ac3"] is solve_ac3


def test_mrv_combinations_are_registered():
    assert SOLVERS["forward-checking-mrv"] is solve_forward_checking_mrv
    assert SOLVERS["ac3-mrv"] is solve_ac3_mrv


def test_lcv_combinations_are_registered():
    assert SOLVERS["forward-checking-mrv-lcv"] is solve_forward_checking_mrv_lcv
    assert SOLVERS["ac3-mrv-lcv"] is solve_ac3_mrv_lcv


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_every_solver_solves_known_puzzles(solver, puzzle, expected):
    result = solver(puzzle)

    assert result.solution == expected
    assert is_valid_solution(puzzle, result.solution)
    assert result.nodes == puzzle.count("0") + result.backtracks
    assert result.elapsed > 0


def test_every_solver_accepts_dot_as_empty_cell(solver):
    assert solver(PUZZLE.replace("0", ".")).solution == SOLUTION


def test_every_solver_keeps_the_input_board(solver):
    board = Board.from_string(PUZZLE)

    assert solver(board).solution == SOLUTION
    assert board.to_string() == PUZZLE


def test_every_solver_solves_the_empty_grid(solver):
    result = solver(EMPTY_GRID)

    assert result.solution is not None
    assert is_valid_solution(EMPTY_GRID, result.solution)


def test_every_solver_returns_a_solved_grid_as_is(solver):
    result = solver(SOLUTION)

    assert result.solution == SOLUTION
    assert (result.nodes, result.backtracks) == (0, 0)


@pytest.mark.parametrize("puzzle", NO_SOLUTION)
def test_every_solver_reports_no_solution(solver, puzzle):
    result = solver(puzzle)

    assert result.solution is None
    assert not result.success
    assert result.nodes == result.backtracks


@pytest.mark.parametrize("puzzle", ["55" + "0" * 79, "123"])
def test_every_solver_rejects_invalid_input(solver, puzzle):
    with pytest.raises(InvalidBoardError):
        solver(puzzle)


def test_every_solver_is_deterministic(solver):
    first = solver(PUZZLE)
    second = solver(PUZZLE)

    assert (first.nodes, first.backtracks) == (second.nodes, second.backtracks)


@pytest.mark.slow
def test_every_solver_solves_a_hard_puzzle(solver):
    result = solver(HARD)

    assert result.solution is not None
    assert is_valid_solution(HARD, result.solution)
