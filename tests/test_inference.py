from copy import deepcopy

from sudoku.board import Board
from sudoku.csp import PEERS, SudokuCSP
from sudoku.inference import forward_check, remove_value, restore_domains

CELL = 40
VALUE = 5


def _empty_csp() -> SudokuCSP:
    return SudokuCSP(Board.from_string("." * 81))


def test_forward_check_removes_value_only_from_neighbors():
    csp = _empty_csp()
    csp.domains[CELL] = {VALUE}

    assert forward_check(csp, [CELL], [])

    for cell in csp.variables:
        if cell == CELL:
            assert csp.domains[cell] == {VALUE}
        elif cell in PEERS[CELL]:
            assert csp.domains[cell] == set(range(1, 10)) - {VALUE}
        else:
            assert csp.domains[cell] == set(range(1, 10))


def test_forward_check_does_not_propagate_in_chain():
    csp = _empty_csp()
    csp.domains[0] = {5}
    csp.domains[8] = {5, 7}
    csp.domains[80] = {7, 9}

    assert forward_check(csp, [0], [])

    assert csp.domains[8] == {7}
    assert csp.domains[80] == {7, 9}


def test_forward_check_detects_empty_domain():
    csp = _empty_csp()
    csp.domains[0] = {5}
    csp.domains[8] = {5}

    assert not forward_check(csp, [0], [])
    assert csp.domains[8] == set()


def test_restore_recovers_domains_after_success():
    csp = _empty_csp()
    csp.domains[CELL] = {VALUE}
    before = deepcopy(csp.domains)
    trail = []

    assert forward_check(csp, [CELL], trail)
    assert csp.domains != before
    restore_domains(csp, trail)

    assert csp.domains == before
    assert trail == []


def test_restore_recovers_domains_after_interrupted_check():
    csp = _empty_csp()
    csp.domains[CELL] = {VALUE}
    for neighbor in PEERS[CELL]:
        csp.domains[neighbor] = {VALUE}
    before = deepcopy(csp.domains)
    trail = []

    assert not forward_check(csp, [CELL], trail)
    assert len(trail) == 1
    restore_domains(csp, trail)

    assert csp.domains == before


def test_restore_keeps_values_removed_by_an_earlier_choice():
    csp = _empty_csp()
    neighbor = min(PEERS[CELL])
    remove_value(csp, neighbor, VALUE, [])
    csp.domains[CELL] = {VALUE}
    before = deepcopy(csp.domains)
    trail = []

    assert forward_check(csp, [CELL], trail)
    restore_domains(csp, trail)

    assert csp.domains == before
    assert VALUE not in csp.domains[neighbor]
