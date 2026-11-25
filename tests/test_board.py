"""Testes da representação do tabuleiro (tarefa #2)."""

import pytest

from sudoku.board import Board, GivenCellError, InvalidBoardError

# Puzzle clássico (Wikipedia/pitch do projeto) e sua solução conhecida.
PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"


# --- Carregamento de tabuleiros válidos ---------------------------------------


def test_loads_given_values_at_their_positions():
    board = Board.from_string(PUZZLE)

    assert board.get(0, 0) == 5
    assert board.get(0, 1) == 3
    assert board.get(0, 4) == 7
    assert board.get(4, 5) == 3  # índice 41
    assert board.get(8, 8) == 9


def test_zero_is_loaded_as_empty_cell():
    board = Board.from_string(PUZZLE)

    assert board.get(0, 2) == 0
    assert not board.is_given(0, 2)


def test_nonzero_values_are_marked_as_givens():
    board = Board.from_string(PUZZLE)

    assert board.is_given(0, 0)
    assert board.is_given(8, 8)
    assert len(board.givens) == 30  # PUZZLE tem 30 pistas


def test_dot_is_accepted_as_empty_cell():
    dotted = PUZZLE.replace("0", ".")

    board = Board.from_string(dotted)

    assert board.get(0, 2) == 0
    assert board.to_string() == PUZZLE


def test_empty_board_is_valid():
    board = Board.from_string("0" * 81)

    assert board.givens == frozenset()
    assert board.get(4, 4) == 0


def test_solved_board_is_valid():
    board = Board.from_string(SOLUTION)

    assert len(board.givens) == 81
    assert board.get(0, 2) == 4


# --- Entradas inválidas -------------------------------------------------------


@pytest.mark.parametrize("length", [0, 80, 82])
def test_rejects_wrong_length(length):
    with pytest.raises(InvalidBoardError, match=rf"81 caracteres.*{length}"):
        Board.from_string("0" * length)


def test_rejects_trailing_newline_as_wrong_length():
    with pytest.raises(InvalidBoardError, match="82"):
        Board.from_string(PUZZLE + "\n")


@pytest.mark.parametrize("char", ["x", "-", " ", "*"])
def test_rejects_invalid_character_and_reports_position(char):
    text = PUZZLE[:5] + char + PUZZLE[6:]  # posição 5 = linha 0, coluna 5

    with pytest.raises(InvalidBoardError, match=r"posição 5 \(linha 0, coluna 5\)"):
        Board.from_string(text)


def test_invalid_character_message_shows_the_character():
    text = PUZZLE[:5] + "x" + PUZZLE[6:]

    with pytest.raises(InvalidBoardError, match="'x'"):
        Board.from_string(text)


def test_rejects_non_string_input():
    with pytest.raises(TypeError):
        Board.from_string(list(PUZZLE))


def test_invalid_board_error_is_a_value_error():
    with pytest.raises(ValueError):
        Board.from_string("123")


def _with_fives_at(*indices):
    cells = ["0"] * 81
    for i in indices:
        cells[i] = "5"
    return "".join(cells)


# Linhas e colunas testadas no começo, no meio e no fim da grade, para pegar
# erros que deixem a última linha ou coluna de fora da verificação.
@pytest.mark.parametrize(
    "first, second, row",
    [
        (0, 1, 0),  # (0,0) e (0,1)
        (36, 41, 4),  # (4,0) e (4,5)
        (72, 80, 8),  # (8,0) e (8,8)
    ],
)
def test_rejects_repeated_given_in_same_row(first, second, row):
    with pytest.raises(InvalidBoardError, match=rf"valor 5.*linha {row}"):
        Board.from_string(_with_fives_at(first, second))


@pytest.mark.parametrize(
    "first, second, col",
    [
        (0, 9, 0),  # (0,0) e (1,0)
        (4, 76, 4),  # (0,4) e (8,4)
        (8, 53, 8),  # (0,8) e (5,8)
    ],
)
def test_rejects_repeated_given_in_same_column(first, second, col):
    with pytest.raises(InvalidBoardError, match=rf"valor 5.*coluna {col}"):
        Board.from_string(_with_fives_at(first, second))


@pytest.mark.parametrize(
    "first, second, block",
    [
        (0, 10, 0),  # (0,0) e (1,1): bloco superior esquerdo
        (30, 50, 4),  # (3,3) e (5,5): bloco central
        (60, 80, 8),  # (6,6) e (8,8): bloco inferior direito
    ],
)
def test_rejects_repeated_given_in_same_block(first, second, block):
    # As duas casas estão no mesmo bloco, mas em linhas e colunas diferentes.
    with pytest.raises(InvalidBoardError, match=rf"valor 5.*bloco {block}"):
        Board.from_string(_with_fives_at(first, second))


def test_conflict_message_reports_both_cells():
    text = _with_fives_at(0, 10)

    with pytest.raises(InvalidBoardError, match=r"\(0, 0\).*\(1, 1\)"):
        Board.from_string(text)


def test_repeated_value_in_different_units_is_not_a_conflict():
    text = "5" + "0" * 12 + "5" + "0" * 67  # (0,0) e (1,4): linha, coluna e bloco diferentes

    board = Board.from_string(text)

    assert board.get(1, 4) == 5


def test_constructor_accepts_list_of_ints():
    board = Board([int(ch) for ch in PUZZLE])

    assert board.to_string() == PUZZLE
    assert board.is_given(0, 0)


@pytest.mark.parametrize("bad_value", [10, -1, "5", 2.0, None, True])
def test_constructor_rejects_values_outside_0_to_9(bad_value):
    cells = [0] * 81
    cells[7] = bad_value

    with pytest.raises(InvalidBoardError, match="posição 7"):
        Board(cells)


def test_constructor_rejects_wrong_number_of_cells():
    with pytest.raises(InvalidBoardError, match="81"):
        Board([0] * 80)


def test_constructor_checks_conflicts():
    cells = [0] * 81
    cells[0] = cells[1] = 5

    with pytest.raises(InvalidBoardError, match="Conflito"):
        Board(cells)


# --- Consulta e modificação de casas ------------------------------------------


def test_set_fills_an_empty_cell():
    board = Board.from_string(PUZZLE)

    board.set(0, 2, 4)

    assert board.get(0, 2) == 4
    assert board.to_string()[2] == "4"


def test_set_zero_clears_a_filled_cell():
    board = Board.from_string(PUZZLE)
    board.set(0, 2, 4)

    board.set(0, 2, 0)

    assert board.get(0, 2) == 0


def test_set_does_not_turn_cell_into_given():
    board = Board.from_string(PUZZLE)

    board.set(0, 2, 4)

    assert not board.is_given(0, 2)
    assert len(board.givens) == 30


def test_set_on_given_raises_and_keeps_original_value():
    board = Board.from_string(PUZZLE)

    with pytest.raises(GivenCellError, match=r"\(0, 0\)"):
        board.set(0, 0, 1)

    assert board.get(0, 0) == 5


def test_clearing_a_given_is_also_rejected():
    board = Board.from_string(PUZZLE)

    with pytest.raises(GivenCellError):
        board.set(0, 0, 0)

    assert board.get(0, 0) == 5


@pytest.mark.parametrize("bad_value", [10, -1, "4", 4.0, None, True])
def test_set_rejects_invalid_values(bad_value):
    board = Board.from_string(PUZZLE)

    with pytest.raises(ValueError, match="1-9"):
        board.set(0, 2, bad_value)

    assert board.get(0, 2) == 0


@pytest.mark.parametrize("row, col", [(0, 9), (9, 0), (-1, 0), (0, -1), (9, 9)])
def test_coordinates_outside_the_grid_are_rejected(row, col):
    board = Board.from_string(PUZZLE)

    with pytest.raises(IndexError, match="0 a 8"):
        board.get(row, col)
    with pytest.raises(IndexError):
        board.set(row, col, 1)
    with pytest.raises(IndexError):
        board.is_given(row, col)


def test_changes_do_not_affect_another_board_from_same_string():
    first = Board.from_string(PUZZLE)
    second = Board.from_string(PUZZLE)

    first.set(0, 2, 4)

    assert second.get(0, 2) == 0


def test_board_does_not_share_the_list_it_was_built_from():
    cells = [int(ch) for ch in PUZZLE]
    board = Board(cells)

    cells[2] = 4

    assert board.get(0, 2) == 0


def test_givens_survive_filling_and_clearing_every_empty_cell():
    board = Board.from_string(PUZZLE)
    empty_cells = [divmod(i, 9) for i, ch in enumerate(PUZZLE) if ch == "0"]

    for row, col in empty_cells:
        board.set(row, col, int(SOLUTION[row * 9 + col]))
    assert board.to_string() == SOLUTION

    for row, col in empty_cells:
        board.set(row, col, 0)
    assert board.to_string() == PUZZLE
    assert len(board.givens) == 30


def test_every_given_rejects_changes():
    board = Board.from_string(PUZZLE)
    given_cells = [divmod(i, 9) for i, ch in enumerate(PUZZLE) if ch != "0"]

    for row, col in given_cells:
        with pytest.raises(GivenCellError):
            board.set(row, col, 0)

    assert board.to_string() == PUZZLE


def test_givens_cannot_be_changed_from_outside():
    board = Board.from_string(PUZZLE)

    with pytest.raises(AttributeError):
        board.givens.add(2)  # tentar marcar a casa (0, 2) como pista

    assert not board.is_given(0, 2)


# --- Exibição e serialização --------------------------------------------------

PUZZLE_DISPLAY = """\
5 3 . | . 7 . | . . .
6 . . | 1 9 5 | . . .
. 9 8 | . . . | . 6 .
------+-------+------
8 . . | . 6 . | . . 3
4 . . | 8 . 3 | . . 1
7 . . | . 2 . | . . 6
------+-------+------
. 6 . | . . . | 2 8 .
. . . | 4 1 9 | . . 5
. . . | . 8 . | . 7 9"""


def test_str_shows_grid_with_block_separators():
    board = Board.from_string(PUZZLE)

    assert str(board) == PUZZLE_DISPLAY


def test_str_shows_values_filled_after_loading():
    board = Board.from_string(PUZZLE)

    board.set(0, 2, 4)

    assert str(board).splitlines()[0] == "5 3 4 | . 7 . | . . ."


def test_to_string_round_trips_through_from_string():
    board = Board.from_string(PUZZLE.replace("0", "."))

    assert Board.from_string(board.to_string()).to_string() == PUZZLE


def test_repr_shows_current_grid():
    board = Board.from_string(PUZZLE)

    assert repr(board) == f"Board.from_string({PUZZLE!r})"
