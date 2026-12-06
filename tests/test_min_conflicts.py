
import pytest

from sudoku.board import Board, InvalidBoardError
from sudoku.solvers import solve_min_conflicts
from sudoku.solvers.min_conflicts import count_conflicts
from sudoku.validation import is_valid_solution

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
CLASSIC_SOL = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"


def test_solves_a_valid_puzzle_and_preserves_clues():
    result = solve_min_conflicts(
        CLASSIC,
        max_iterations=20_000,
        max_restarts=10,
        seed=7,
    )

    assert result.success
    assert result.solution is not None
    assert is_valid_solution(CLASSIC, result.solution)


def test_accepts_board_and_does_not_modify_it():
    board = Board.from_string(CLASSIC)
    result = solve_min_conflicts(board, seed=7)

    assert result.success
    assert board.to_string() == CLASSIC


def test_already_solved_board_is_returned_unchanged():
    result = solve_min_conflicts(CLASSIC_SOL)

    assert result.solution == CLASSIC_SOL
    assert result.nodes == result.backtracks == 0


def test_reports_failure_when_iteration_limit_is_zero():
    result = solve_min_conflicts(
        CLASSIC,
        max_iterations=0,
        max_restarts=1,
        seed=1,
    )

    assert result.solution is None
    assert not result.success


def test_conflicting_clues_are_rejected():
    with pytest.raises(InvalidBoardError):
        solve_min_conflicts("55" + "0" * 79)


def test_conflict_counter_counts_duplicate_pairs():
    assert count_conflicts("100000001" + "0" * 72) == 1


@pytest.mark.parametrize(
    "kwargs",
    [{"max_iterations": -1}, {"max_restarts": 0}],
)
def test_rejects_invalid_limits(kwargs):
    with pytest.raises(ValueError):
        solve_min_conflicts(CLASSIC, **kwargs)


def test_same_seed_produces_reproducible_results():
    first = solve_min_conflicts(
        CLASSIC,
        max_iterations=20_000,
        max_restarts=10,
        seed=42,
    )

    second = solve_min_conflicts(
        CLASSIC,
        max_iterations=20_000,
        max_restarts=10,
        seed=42,
    )

    assert first.solution == second.solution
    assert first.nodes == second.nodes
    assert first.backtracks == second.backtracks
    assert first.iterations == second.iterations
    assert first.initial_conflicts == second.initial_conflicts
    assert first.final_conflicts == second.final_conflicts


def test_reports_search_metrics_on_success():
    result = solve_min_conflicts(
        CLASSIC,
        max_iterations=20_000,
        max_restarts=10,
        seed=7,
    )

    assert result.success
    assert result.iterations is not None
    assert result.initial_conflicts is not None
    assert result.final_conflicts == 0

    assert result.iterations >= 0
    assert result.initial_conflicts >= 0
    assert result.final_conflicts <= result.initial_conflicts

    metrics = result.metrics()

    assert metrics["iterations"] == result.iterations
    assert metrics["initial_conflicts"] == result.initial_conflicts
    assert metrics["final_conflicts"] == 0


def test_reports_conflict_metrics_when_search_fails():
    result = solve_min_conflicts(
        CLASSIC,
        max_iterations=0,
        max_restarts=1,
        seed=1,
    )

    assert not result.success
    assert result.iterations == 0
    assert result.initial_conflicts is not None
    assert result.final_conflicts == result.initial_conflicts
    assert result.final_conflicts > 0
