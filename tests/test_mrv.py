import pytest

from sudoku.board import Board
from sudoku.csp import SudokuCSP
from sudoku.heuristics import select_first, select_mrv
from sudoku.inference import ac3, forward_check
from sudoku.solvers import solve_ac3_mrv, solve_forward_checking_mrv
from sudoku.solvers.csp_search import DomainSearch

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
HARD = "8..........36......7..9.2...5...7.......457.....1...3...1....68..85...1..9....4.."
NO_SOLUTION = "...456789" + "3........" + "." * 63


def _csp(puzzle: str = "." * 81) -> SudokuCSP:
    return SudokuCSP(Board.from_string(puzzle))


def test_selects_the_cell_with_the_smallest_domain():
    csp = _csp()
    csp.domains[10] = {1, 2, 3}
    csp.domains[50] = {4, 5}

    assert select_mrv(csp, csp.variables) == 50


def test_ignores_assigned_cells():
    csp = _csp()
    csp.domains[10] = {1}
    csp.domains[50] = {4, 5}
    unassigned = [cell for cell in csp.variables if cell != 10]

    assert select_mrv(csp, unassigned) == 50


@pytest.mark.parametrize("unassigned", [[20, 50, 70], [70, 50, 20]])
def test_ties_are_broken_by_the_lowest_cell(unassigned):
    csp = _csp()
    csp.domains[50] = {4, 5}
    csp.domains[70] = {1, 2}

    assert select_mrv(csp, unassigned) == 50


def test_select_first_follows_the_grid_order():
    csp = _csp()
    csp.domains[50] = {4, 5}

    assert select_first(csp, [20, 50, 70]) == 20


@pytest.mark.parametrize("inference", [forward_check, ac3])
def test_search_selects_each_empty_cell_once_and_never_a_clue(inference):
    selected = []

    def record(csp, unassigned):
        cell = select_mrv(csp, unassigned)
        selected.append(cell)
        return cell

    board = Board.from_string(CLASSIC)
    search = DomainSearch(SudokuCSP(board), inference, record)

    assert search.run()
    assert search.backtracks == 0
    assert sorted(selected) == [cell for cell in range(81) if cell not in board.givens]


def test_failed_search_restores_the_unassigned_cells():
    search = DomainSearch(_csp(NO_SOLUTION), forward_check, select_mrv)
    before = list(search.unassigned)

    assert not search.run()
    assert search.backtracks > 0
    assert search.unassigned == before


@pytest.mark.parametrize("solver", [solve_forward_checking_mrv, solve_ac3_mrv])
def test_classic_puzzle_is_solved_without_backtracking(solver):
    result = solver(CLASSIC)

    assert (result.nodes, result.backtracks) == (51, 0)


@pytest.mark.slow
@pytest.mark.parametrize(
    ("solver", "nodes"), [(solve_forward_checking_mrv, 10101), (solve_ac3_mrv, 3366)]
)
def test_known_metrics_for_hard_puzzle(solver, nodes):
    result = solver(HARD)

    assert (result.nodes, result.backtracks) == (nodes, nodes - 60)
