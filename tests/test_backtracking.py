"""Testes do Backtracking básico e de suas métricas (tarefas #5 e #7)."""

import pytest

from sudoku.board import Board, InvalidBoardError
from sudoku.solvers import SolveResult, solve_backtracking
from sudoku.validation import is_valid_solution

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


def _empty_count(puzzle: str) -> int:
    return sum(ch in "0." for ch in puzzle)


# --- Resolve Sudokus conhecidos (#5) --------------------------------------------


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_solves_known_puzzles(puzzle, expected):
    result = solve_backtracking(puzzle)

    assert result.success
    assert result.solution == expected


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_solution_respects_all_rules_and_keeps_clues(puzzle, expected):
    result = solve_backtracking(puzzle)

    assert result.solution is not None
    assert is_valid_solution(puzzle, result.solution)


def test_clues_are_never_changed():
    result = solve_backtracking(CLASSIC)

    assert result.solution is not None
    for clue, value in zip(CLASSIC, result.solution, strict=True):
        if clue != "0":
            assert value == clue


def test_accepts_dot_as_empty_cell():
    assert solve_backtracking(CLASSIC.replace("0", ".")).solution == CLASSIC_SOL


def test_accepts_board_object():
    assert solve_backtracking(Board.from_string(CLASSIC)).solution == CLASSIC_SOL


def test_does_not_modify_the_input_board():
    board = Board.from_string(CLASSIC)

    solve_backtracking(board)

    assert board.to_string() == CLASSIC


def test_solves_empty_grid_with_a_valid_grid():
    result = solve_backtracking(EMPTY_GRID)

    assert result.solution is not None
    assert is_valid_solution(EMPTY_GRID, result.solution)


def test_already_solved_grid_is_returned_as_is():
    result = solve_backtracking(CLASSIC_SOL)

    assert result.solution == CLASSIC_SOL
    assert (result.nodes, result.backtracks) == (0, 0)


# --- Ausência de solução e entradas inválidas -----------------------------------


@pytest.mark.parametrize("puzzle", [NO_SOLUTION_IMMEDIATE, NO_SOLUTION_AFTER_SEARCH])
def test_reports_no_solution(puzzle):
    result = solve_backtracking(puzzle)

    assert result.solution is None
    assert not result.success


def test_conflicting_clues_are_rejected():
    with pytest.raises(InvalidBoardError):
        solve_backtracking("55" + "0" * 79)


def test_wrong_length_is_rejected():
    with pytest.raises(InvalidBoardError):
        solve_backtracking("123")


# --- Métricas (#7) --------------------------------------------------------------


def test_returns_a_solve_result():
    assert isinstance(solve_backtracking(CLASSIC), SolveResult)


@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_metrics_are_consistent_when_solved(puzzle, expected):
    result = solve_backtracking(puzzle)

    # Cada atribuição ou fica na solução final (uma por casa vazia) ou foi desfeita.
    assert result.nodes == _empty_count(puzzle) + result.backtracks
    assert result.backtracks >= 0


def test_no_solution_is_found_only_after_trying_and_undoing_values():
    result = solve_backtracking(NO_SOLUTION_AFTER_SEARCH)

    # Sem solução, toda atribuição acaba desfeita: aqui, os dois valores da casa (0, 1).
    assert (result.nodes, result.backtracks) == (2, 2)


def test_metrics_are_deterministic():
    first = solve_backtracking(GRID1)
    second = solve_backtracking(GRID1)

    assert (first.nodes, first.backtracks) == (second.nodes, second.backtracks)


def test_known_metrics_for_classic_puzzle():
    """Valores de referência do baseline: uma mudança aqui significa que a busca mudou."""
    result = solve_backtracking(CLASSIC)

    assert (result.nodes, result.backtracks) == (4208, 4157)


def test_elapsed_time_is_recorded():
    result = solve_backtracking(CLASSIC)

    assert isinstance(result.elapsed, float)
    assert result.elapsed > 0


def test_result_is_immutable():
    result = solve_backtracking(CLASSIC)

    with pytest.raises(AttributeError):
        result.nodes = 0  # type: ignore[misc]
