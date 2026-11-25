"""Testes da modelagem do Sudoku como CSP (tarefa #3)."""

from collections import Counter

from sudoku.board import Board
from sudoku.csp import BOXES, COLS, PEERS, ROWS, UNITS, SudokuCSP

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"


def _violated_units(grid):
    """Unidades em que algum valor se repete na grade dada (string de 81 dígitos)."""
    return [unit for unit in UNITS if len({grid[i] for i in unit}) < 9]

# --- Restrições Alldiff (unidades) --------------------------------------------


def test_there_are_27_alldiff_constraints():
    assert len(UNITS) == 27
    assert len(set(UNITS)) == 27  # nenhuma restrição repetida


def test_units_are_the_rows_columns_and_blocks():
    assert set(UNITS) == set(ROWS) | set(COLS) | set(BOXES)
    assert (len(ROWS), len(COLS), len(BOXES)) == (9, 9, 9)


def test_rows_hold_consecutive_cells():
    assert ROWS[0] == (0, 1, 2, 3, 4, 5, 6, 7, 8)
    assert ROWS[8] == (72, 73, 74, 75, 76, 77, 78, 79, 80)


def test_columns_step_by_nine():
    assert COLS[0] == (0, 9, 18, 27, 36, 45, 54, 63, 72)
    assert COLS[8] == (8, 17, 26, 35, 44, 53, 62, 71, 80)


def test_blocks_are_3x3_squares():
    assert BOXES[0] == (0, 1, 2, 9, 10, 11, 18, 19, 20)
    assert BOXES[4] == (30, 31, 32, 39, 40, 41, 48, 49, 50)
    assert BOXES[8] == (60, 61, 62, 69, 70, 71, 78, 79, 80)


def test_each_unit_has_nine_distinct_cells():
    for unit in UNITS:
        assert len(unit) == 9
        assert len(set(unit)) == 9
        assert all(0 <= cell <= 80 for cell in unit)


def test_each_cell_is_in_exactly_three_units():
    # Uma linha, uma coluna e um bloco.
    count = Counter(cell for unit in UNITS for cell in unit)

    assert set(count) == set(range(81))
    assert set(count.values()) == {3}


def test_known_solution_satisfies_all_27_constraints():
    assert _violated_units(SOLUTION) == []
    for unit in UNITS:
        assert sorted(SOLUTION[i] for i in unit) == list("123456789")


def test_swapping_two_cells_of_a_row_breaks_exactly_their_columns():
    # Trocar (0, 0) e (0, 1) não muda o conteúdo da linha 0 nem do bloco 0,
    # mas repete o 3 na coluna 0 e o 5 na coluna 1.
    broken = SOLUTION[1] + SOLUTION[0] + SOLUTION[2:]

    assert _violated_units(broken) == [COLS[0], COLS[1]]


def test_swapping_two_cells_of_a_column_breaks_exactly_their_rows():
    # Trocar (0, 0) e (1, 0) mantém a coluna 0 e o bloco 0, mas quebra as linhas 0 e 1.
    cells = list(SOLUTION)
    cells[0], cells[9] = cells[9], cells[0]

    assert _violated_units("".join(cells)) == [ROWS[0], ROWS[1]]


def test_swapping_cells_across_blocks_breaks_the_blocks():
    # Trocar (0, 0) e (0, 3) mantém a linha 0, mas quebra as colunas 0 e 3
    # e os blocos 0 e 1.
    cells = list(SOLUTION)
    cells[0], cells[3] = cells[3], cells[0]

    assert _violated_units("".join(cells)) == [COLS[0], COLS[3], BOXES[0], BOXES[1]]


# --- Vizinhos -----------------------------------------------------------------


def test_every_cell_has_exactly_20_distinct_neighbors():
    # Sem remover repetições seriam 24: a linha e a coluna se cruzam com o bloco
    # em 2 casas cada.
    assert len(PEERS) == 81
    for cell in range(81):
        neighbors = list(PEERS[cell])
        assert len(neighbors) == 20
        assert len(set(neighbors)) == 20


def test_neighbors_of_top_left_corner():
    row = {1, 2, 3, 4, 5, 6, 7, 8}
    col = {9, 18, 27, 36, 45, 54, 63, 72}
    rest_of_block = {10, 11, 19, 20}

    assert set(PEERS[0]) == row | col | rest_of_block


def test_neighbors_of_center_cell():
    row = {36, 37, 38, 39, 41, 42, 43, 44}
    col = {4, 13, 22, 31, 49, 58, 67, 76}
    rest_of_block = {30, 32, 48, 50}

    assert set(PEERS[40]) == row | col | rest_of_block


def test_a_cell_is_not_its_own_neighbor():
    for cell in range(81):
        assert cell not in PEERS[cell]


def test_neighborhood_is_symmetric():
    for cell in range(81):
        for other in PEERS[cell]:
            assert cell in PEERS[other]


def test_known_solution_gives_different_values_to_every_pair_of_neighbors():
    for cell in range(81):
        for other in PEERS[cell]:
            assert SOLUTION[cell] != SOLUTION[other]


def test_cells_sharing_no_unit_are_not_neighbors():
    # (0, 0) e (1, 4): linha, coluna e bloco diferentes.
    assert 13 not in PEERS[0]


# --- Variáveis e domínios -----------------------------------------------------


def test_there_is_one_variable_per_cell():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    assert csp.variables == tuple(range(81))


def test_empty_cell_domain_is_one_to_nine():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    assert csp.domains[2] == {1, 2, 3, 4, 5, 6, 7, 8, 9}  # casa (0, 2), vazia


def test_given_cell_domain_is_only_its_value():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    assert csp.domains[0] == {5}  # casa (0, 0)
    assert csp.domains[80] == {9}  # casa (8, 8)


def test_every_variable_has_a_domain():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    sizes = Counter(len(csp.domains[v]) for v in csp.variables)

    assert sizes == {1: 30, 9: 51}  # 30 pistas e 51 casas vazias


def test_domains_are_independent_between_cells():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    csp.domains[2].discard(1)

    assert 1 in csp.domains[3]


def test_domains_are_independent_between_csps():
    board = Board.from_string(PUZZLE)
    first, second = SudokuCSP(board), SudokuCSP(board)

    first.domains[2].discard(1)

    assert 1 in second.domains[2]


def test_csp_exposes_constraints_and_neighbors():
    csp = SudokuCSP(Board.from_string(PUZZLE))

    assert len(csp.constraints) == 27
    assert set(csp.neighbors[0]) == set(PEERS[0])
