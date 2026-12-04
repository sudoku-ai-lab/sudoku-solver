import pytest

from sudoku.board import Board
from sudoku.csp import PEERS, SudokuCSP
from sudoku.heuristics import order_ascending, order_lcv, select_first, select_mrv
from sudoku.inference import ac3, forward_check
from sudoku.solvers import solve_ac3_mrv_lcv, solve_forward_checking_mrv_lcv
from sudoku.solvers.csp_search import DomainSearch
from sudoku.validation import is_valid_solution

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
HARD = "8..........36......7..9.2...5...7.......457.....1...3...1....68..85...1..9....4.."
EMPTY = "." * 81


def _csp(puzzle: str = EMPTY) -> SudokuCSP:
    return SudokuCSP(Board.from_string(puzzle))


def test_value_that_rules_out_fewer_neighbor_options_comes_first():
    csp = _csp()
    csp.domains[0] = {1, 2, 3}
    # Os outros 8 vizinhos da linha 0 deixam de ter o 3, então escolher 3
    # na casa 0 corta opções de apenas 12 vizinhos, contra 20 do 1 e do 2.
    for cell in range(1, 9):
        csp.domains[cell] = {1, 2}

    assert order_lcv(csp, 0) == [3, 1, 2]


def test_impact_counts_how_many_neighbors_would_lose_the_value():
    csp = _csp()
    csp.domains[0] = {4, 5, 6}
    for cell in (1, 2, 3):  # 3 vizinhos perdem o 4
        csp.domains[cell] = {5, 6}
    for cell in (9, 18):  # 2 vizinhos perdem o 6
        csp.domains[cell] = {4, 5}

    # Impactos: 4 -> 17, 5 -> 20, 6 -> 18.
    assert order_lcv(csp, 0) == [4, 6, 5]


def test_ties_are_broken_by_the_smallest_value():
    csp = _csp()
    csp.domains[0] = {7, 2, 9, 4}

    assert order_lcv(csp, 0) == [2, 4, 7, 9]


def test_cells_that_are_not_neighbors_do_not_count():
    csp = _csp()
    csp.domains[0] = {1, 2}
    outsiders = [cell for cell in range(1, 81) if cell not in PEERS[0]]
    for cell in outsiders:
        csp.domains[cell] = {2}

    assert order_lcv(csp, 0) == [1, 2]


def test_ordering_does_not_change_any_domain():
    csp = _csp(CLASSIC)
    before = {cell: set(domain) for cell, domain in csp.domains.items()}

    order_lcv(csp, 2)

    assert csp.domains == before


def test_order_ascending_follows_the_numeric_order():
    csp = _csp()
    csp.domains[0] = {8, 3, 5}

    assert order_ascending(csp, 0) == [3, 5, 8]


def test_search_tries_values_in_the_order_given():
    def descending(csp, cell):
        return sorted(csp.domains[cell], reverse=True)

    csp = _csp()
    search = DomainSearch(csp, forward_check, select_first, descending)

    assert search.run()
    first_row = "".join(str(next(iter(csp.domains[cell]))) for cell in range(9))
    assert first_row == "987654321"


@pytest.mark.parametrize("inference", [forward_check, ac3])
def test_search_asks_lcv_once_per_assigned_cell(inference):
    ordered = []

    def record(csp, cell):
        values = order_lcv(csp, cell)
        assert sorted(values) == sorted(csp.domains[cell])
        ordered.append(cell)
        return values

    board = Board.from_string(CLASSIC)
    search = DomainSearch(SudokuCSP(board), inference, select_mrv, record)

    assert search.run()
    assert sorted(ordered) == [cell for cell in range(81) if cell not in board.givens]


@pytest.mark.parametrize("solver", [solve_forward_checking_mrv_lcv, solve_ac3_mrv_lcv])
def test_classic_puzzle_is_solved_without_backtracking(solver):
    result = solver(CLASSIC)

    assert is_valid_solution(CLASSIC, result.solution)
    assert (result.nodes, result.backtracks) == (51, 0)


@pytest.mark.slow
@pytest.mark.parametrize("solver", [solve_forward_checking_mrv_lcv, solve_ac3_mrv_lcv])
def test_hard_puzzle_is_solved_with_lcv(solver):
    result = solver(HARD)

    assert is_valid_solution(HARD, result.solution)
    assert result.nodes == HARD.count(".") + result.backtracks
