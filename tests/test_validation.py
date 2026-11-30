"""Testes do validador de soluções (tarefa #7)."""

from sudoku.validation import is_valid_solution

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"


def test_accepts_the_known_solution():
    assert is_valid_solution(PUZZLE, SOLUTION)


def test_rejects_a_repeated_value():
    # A terceira casa não é pista (era 0 no puzzle). Trocar o 4 dela por 3 repete o 3 da
    # linha 0 sem mexer em nenhuma pista.
    broken = SOLUTION[:2] + "3" + SOLUTION[3:]
    assert PUZZLE[2] == "0"

    assert not is_valid_solution(PUZZLE, broken)


def test_rejects_a_changed_clue():
    # Troca o 5 e o 3 (pistas) de lugar: linhas e blocos continuam com 1 a 9,
    # mas as pistas originais foram alteradas.
    swapped = "35" + SOLUTION[2:]

    assert not is_valid_solution(PUZZLE, swapped)


def test_rejects_empty_cells():
    assert not is_valid_solution(PUZZLE, PUZZLE)


def test_rejects_wrong_size():
    assert not is_valid_solution(PUZZLE, SOLUTION[:-1])
    assert not is_valid_solution(PUZZLE[:-1], SOLUTION)
