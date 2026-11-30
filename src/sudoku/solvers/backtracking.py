"""Backtracking ingênuo (baseline).

Busca em profundidade que preenche as casas vazias na ordem do índice (0 a 80)
e, em cada uma, tenta os valores de 1 a 9 em ordem. Um valor só é tentado se
não repete nenhum dos 20 vizinhos da casa. Não há inferência (forward checking,
AC-3) nem heurística (MRV, LCV): é a referência contra a qual as outras
abordagens serão comparadas.
"""

from __future__ import annotations

from sudoku.board import CELLS, EMPTY, Board
from sudoku.csp import DIGITS, PEERS


def _is_consistent(cells: list[int], index: int, value: int) -> bool:
    """Diz se colocar value na casa index não repete nenhum vizinho dela."""
    return all(cells[peer] != value for peer in PEERS[index])


def _search(cells: list[int], start: int) -> bool:
    """Preenche as casas vazias a partir de start; True se achou uma solução.

    Quando chega ao fim da grade, cells guarda a solução. Quando falha, cada
    atribuição feita aqui já foi desfeita, e cells volta ao estado de entrada.
    """
    index = start
    while index < CELLS and cells[index] != EMPTY:  # pula as pistas e casas já preenchidas
        index += 1
    if index == CELLS:
        return True  # nenhuma casa vazia sobrou

    for value in DIGITS:
        if not _is_consistent(cells, index, value):
            continue
        cells[index] = value
        if _search(cells, index + 1):
            return True
        cells[index] = EMPTY  # desfaz a atribuição e tenta o próximo valor
    return False


def solve_backtracking(grid: Board | str) -> str | None:
    """Resolve o Sudoku com backtracking ingênuo.

    Aceita um Board ou uma string de 81 caracteres (0 ou . para casa vazia).
    Devolve a solução como string de 81 dígitos (mesmo formato de
    Board.to_string), ou None se o puzzle não tem solução. Entradas inválidas
    geram InvalidBoardError, como em Board.from_string.

    O puzzle recebido não é alterado: a busca trabalha numa cópia da grade e só
    preenche casas vazias, então as pistas originais nunca mudam.
    """
    board = Board.from_string(grid) if isinstance(grid, str) else grid
    cells = [int(ch) for ch in board.to_string()]
    if not _search(cells, 0):
        return None
    return "".join(map(str, cells))
