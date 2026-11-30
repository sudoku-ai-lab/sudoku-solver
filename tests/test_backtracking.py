"""Testes do Backtracking básico (tarefa #5)."""

import pytest

from sudoku.board import Board, InvalidBoardError
from sudoku.csp import UNITS
from sudoku.solvers import solve_backtracking

# Puzzles com solução única e conhecida.
CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
CLASSIC_SOL = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
GRID1 = "003020600900305001001806400008102900700000008006708200002609500800203009005010300"
GRID1_SOL = "483921657967345821251876493548132976729564138136798245372689514814253769695417382"
KNOWN = [(CLASSIC, CLASSIC_SOL), (GRID1, GRID1_SOL)]

EMPTY_GRID = "0" * 81

# Nenhuma pista se repete, mas a casa (0, 8) não aceita valor algum: a linha 0 já tem
# 1 a 8 fora dela e a coluna 8 já tem o 9.
NO_SOLUTION_IMMEDIATE = "12345678." + "........9" + "." * 63
# A casa (0, 1) tem duas opções (2 ou 9), mas as duas deixam a casa (0, 8) sem valor
# (a coluna 8 já tem 2 e 9), então a busca testa as duas e desfaz ambas.
NO_SOLUTION_AFTER_SEARCH = "1.345678." + "........2" + "........9" + "." * 54


def _violated_units(grid):
    """Unidades em que algum valor se repete na grade dada (string de 81 dígitos)."""
    return [unit for unit in UNITS if len({grid[i] for i in unit}) < 9]


# --- Resolve Sudokus conhecidos -------------------------------------------------


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_solves_known_puzzles(puzzle, expected):
    assert solve_backtracking(puzzle) == expected


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_solution_respects_all_27_constraints(puzzle, expected):
    solution = solve_backtracking(puzzle)

    assert solution is not None
    assert len(solution) == 81
    assert set(solution) == set("123456789")
    assert _violated_units(solution) == []


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_clues_are_never_changed(puzzle, expected):
    solution = solve_backtracking(puzzle)

    assert solution is not None
    for clue, value in zip(puzzle, solution, strict=True):
        if clue != "0":
            assert value == clue


def test_accepts_dot_as_empty_cell():
    assert solve_backtracking(CLASSIC.replace("0", ".")) == CLASSIC_SOL


def test_accepts_board_object():
    assert solve_backtracking(Board.from_string(CLASSIC)) == CLASSIC_SOL


def test_does_not_modify_the_input_board():
    board = Board.from_string(CLASSIC)

    solve_backtracking(board)

    assert board.to_string() == CLASSIC


def test_solves_empty_grid_with_a_valid_grid():
    solution = solve_backtracking(EMPTY_GRID)

    assert solution is not None
    assert _violated_units(solution) == []


def test_already_solved_grid_is_returned_as_is():
    assert solve_backtracking(CLASSIC_SOL) == CLASSIC_SOL


# --- Ausência de solução e entradas inválidas -----------------------------------


@pytest.mark.parametrize("puzzle", [NO_SOLUTION_IMMEDIATE, NO_SOLUTION_AFTER_SEARCH])
def test_returns_none_when_there_is_no_solution(puzzle):
    assert solve_backtracking(puzzle) is None


def test_conflicting_clues_are_rejected():
    with pytest.raises(InvalidBoardError):
        solve_backtracking("55" + "0" * 79)


def test_wrong_length_is_rejected():
    with pytest.raises(InvalidBoardError):
        solve_backtracking("123")