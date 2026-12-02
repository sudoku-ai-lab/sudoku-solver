from copy import deepcopy

from sudoku.board import Board
from sudoku.csp import SudokuCSP
from sudoku.inference import ac3, restore_domains, revise
from sudoku.solvers import solve_ac3, solve_forward_checking
from sudoku.solvers.csp_search import DomainSearch

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
HARD = "8..........36......7..9.2...5...7.......457.....1...3...1....68..85...1..9....4.."
DETECTED_IN_CHAIN = "1.345678." + "." * 18 + ".9......." + "." * 18 + "........9" + "." * 18
DETECTED_DURING_SEARCH = "...456789" + "3........" + "." * 63


def _csp(puzzle: str = "." * 81) -> SudokuCSP:
    return SudokuCSP(Board.from_string(puzzle))


def _chain_csp() -> SudokuCSP:
    csp = _csp()
    csp.domains[0] = {5}
    csp.domains[8] = {5, 7}
    csp.domains[80] = {7, 9}
    return csp


def test_revise_removes_value_without_support():
    csp = _chain_csp()
    trail = []

    assert revise(csp, 8, 0, trail)
    assert csp.domains[8] == {7}
    assert trail == [(8, 5)]


def test_revise_keeps_values_with_support():
    csp = _chain_csp()
    trail = []

    assert not revise(csp, 80, 8, trail)
    assert not revise(csp, 1, 8, trail)
    assert csp.domains[80] == {7, 9}
    assert trail == []


def test_ac3_propagates_in_chain():
    csp = _chain_csp()

    assert ac3(csp, [0], [])

    assert csp.domains[8] == {7}
    assert csp.domains[80] == {9}


def test_every_remaining_value_has_support_in_every_neighbor():
    csp = _csp(HARD)

    assert ac3(csp, csp.variables, [])

    for cell in csp.variables:
        for neighbor in csp.neighbors[cell]:
            for value in csp.domains[cell]:
                assert csp.domains[neighbor] - {value}


def test_ac3_detects_inconsistency():
    csp = _csp(DETECTED_IN_CHAIN)

    assert not ac3(csp, csp.variables, [])


def test_restore_recovers_domains_after_chain():
    csp = _chain_csp()
    before = deepcopy(csp.domains)
    trail = []

    assert ac3(csp, [0], trail)
    assert csp.domains != before
    restore_domains(csp, trail)

    assert csp.domains == before


def test_restore_recovers_domains_after_inconsistency():
    csp = _csp(DETECTED_IN_CHAIN)
    before = deepcopy(csp.domains)
    trail = []

    assert not ac3(csp, csp.variables, trail)
    restore_domains(csp, trail)

    assert csp.domains == before


def test_classic_puzzle_is_solved_without_backtracking():
    result = solve_ac3(CLASSIC)

    assert (result.nodes, result.backtracks) == (51, 0)


def test_chain_reveals_no_solution_before_the_search():
    result = solve_ac3(DETECTED_IN_CHAIN)

    assert result.solution is None
    assert (result.nodes, result.backtracks) == (0, 0)
    assert solve_forward_checking(DETECTED_IN_CHAIN).nodes > 0


def test_failed_search_undoes_every_assignment():
    csp = _csp(DETECTED_DURING_SEARCH)
    search = DomainSearch(csp, ac3, start_from_all_cells=True)
    assert ac3(csp, csp.variables, [])
    before = deepcopy(csp.domains)

    assert not search.run()

    assert csp.domains == before
    assert (search.nodes, search.backtracks) == (2, 2)


def test_known_metrics_for_hard_puzzle():
    result = solve_ac3(HARD)

    assert (result.nodes, result.backtracks) == (635, 575)
