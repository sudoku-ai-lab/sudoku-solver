"""Testes do solver de referência com OR-Tools CP-SAT."""

from __future__ import annotations

import builtins
import subprocess
import sys

import pytest

from sudoku.benchmark.ortools_solver import has_ortools, solve_ortools
from sudoku.board import Board, InvalidBoardError
from sudoku.datasets import load_dataset
from sudoku.solvers import SOLVERS, SolveResult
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

requires_ortools = pytest.mark.skipif(
    not has_ortools(), reason="pacote opcional ortools não está instalado"
)


def test_ortools_is_not_registered_as_project_solver():
    assert "ortools" not in SOLVERS


def test_importing_sudoku_and_benchmark_does_not_import_ortools():
    script = (
        "import sys, sudoku, sudoku.solvers, sudoku.benchmark; assert 'ortools' not in sys.modules"
    )
    process = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 0, process.stderr


def test_raises_clear_error_when_ortools_is_missing(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "ortools" or name.startswith("ortools."):
            raise ModuleNotFoundError("No module named 'ortools'")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ModuleNotFoundError, match="experiments"):
        solve_ortools(PUZZLE)


@pytest.mark.parametrize(
    "kwargs",
    [{"num_workers": 0}, {"time_limit": 0}, {"time_limit": -0.5}],
)
def test_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        solve_ortools(PUZZLE, **kwargs)


@requires_ortools
@pytest.mark.parametrize(("puzzle", "expected"), KNOWN)
def test_solves_known_puzzles(puzzle, expected):
    result = solve_ortools(puzzle)

    assert isinstance(result, SolveResult)
    assert result.success
    assert result.solution == expected
    assert is_valid_solution(puzzle, result.solution)
    assert result.elapsed > 0
    assert result.nodes >= 0
    assert result.backtracks >= 0


@requires_ortools
def test_accepts_dot_as_empty_cell():
    result = solve_ortools(PUZZLE.replace("0", "."))

    assert result.solution == SOLUTION
    assert is_valid_solution(PUZZLE, result.solution)


@requires_ortools
def test_accepts_board_without_modifying_it():
    board = Board.from_string(PUZZLE)
    result = solve_ortools(board)

    assert result.solution == SOLUTION
    assert board.to_string() == PUZZLE


@requires_ortools
def test_solves_empty_grid():
    result = solve_ortools(EMPTY_GRID)

    assert result.solution is not None
    assert is_valid_solution(EMPTY_GRID, result.solution)


@requires_ortools
def test_returns_already_solved_grid_with_zero_branches():
    result = solve_ortools(SOLUTION)

    assert result.solution == SOLUTION
    assert (result.nodes, result.backtracks) == (0, 0)


@requires_ortools
@pytest.mark.parametrize("puzzle", NO_SOLUTION)
def test_reports_no_solution_for_unsolvable_puzzles(puzzle):
    result = solve_ortools(puzzle)

    assert result.solution is None
    assert not result.success


@requires_ortools
@pytest.mark.parametrize("puzzle", ["55" + "0" * 79, "123", "x" * 81])
def test_rejects_invalid_input(puzzle):
    with pytest.raises(InvalidBoardError):
        solve_ortools(puzzle)


@requires_ortools
def test_solves_hard_puzzle_deterministically():
    first = solve_ortools(HARD, seed=42)
    second = solve_ortools(HARD, seed=42)

    assert first.solution is not None
    assert is_valid_solution(HARD, first.solution)
    assert first.solution == second.solution
    assert (first.nodes, first.backtracks) == (second.nodes, second.backtracks)


@requires_ortools
def test_accepts_unsigned_32bit_seed_from_benchmark():
    result = solve_ortools(HARD, seed=3_340_831_072)

    assert result.solution is not None
    assert is_valid_solution(HARD, result.solution)


@requires_ortools
def test_metrics_follow_common_solver_interface():
    result = solve_ortools(HARD, seed=0)
    metrics = result.metrics()

    assert set(metrics) == {"success", "nodes", "backtracks", "elapsed"}
    assert metrics["success"] is True


@requires_ortools
@pytest.mark.parametrize("dataset_name", ["easy50", "top95", "hardest"])
def test_solves_dataset_sample(dataset_name):
    dataset = load_dataset(dataset_name)
    for puzzle in dataset.puzzles[:5]:
        result = solve_ortools(puzzle.grid, seed=0)
        assert result.solution is not None
        assert is_valid_solution(puzzle.grid, result.solution)


@requires_ortools
@pytest.mark.slow
@pytest.mark.parametrize("dataset_name", ["easy50", "top95", "hardest"])
def test_solves_full_norvig_datasets(dataset_name):
    dataset = load_dataset(dataset_name)
    for puzzle in dataset.puzzles:
        result = solve_ortools(puzzle.grid, seed=0)
        assert result.solution is not None
        assert is_valid_solution(puzzle.grid, result.solution)
