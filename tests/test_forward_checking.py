from copy import deepcopy

from sudoku.board import Board
from sudoku.csp import SudokuCSP
from sudoku.inference import forward_check
from sudoku.solvers import solve_backtracking, solve_forward_checking
from sudoku.solvers.csp_search import DomainSearch

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
DETECTED_BEFORE_SEARCH = "1.345678." + "........2" + "........9" + "." * 54
DETECTED_DURING_SEARCH = "...456789" + "3........" + "." * 63


def test_known_metrics_for_classic_puzzle():
    result = solve_forward_checking(CLASSIC)

    assert (result.nodes, result.backtracks) == (516, 465)


def test_expands_fewer_nodes_than_backtracking_on_classic_puzzle():
    assert solve_forward_checking(CLASSIC).nodes < solve_backtracking(CLASSIC).nodes


def test_clues_alone_can_reveal_that_there_is_no_solution():
    result = solve_forward_checking(DETECTED_BEFORE_SEARCH)

    assert result.solution is None
    assert (result.nodes, result.backtracks) == (0, 0)


def test_failed_search_undoes_every_assignment():
    csp = SudokuCSP(Board.from_string(DETECTED_DURING_SEARCH))
    search = DomainSearch(csp, forward_check)
    assert forward_check(csp, search.filled, [])
    before = deepcopy(csp.domains)

    assert not search.run()

    assert csp.domains == before
    assert (search.nodes, search.backtracks) == (4, 4)
