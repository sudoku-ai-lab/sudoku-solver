"""Backtracking ingênuo (baseline).

Busca em profundidade que preenche as casas vazias na ordem do índice (0 a 80)
e, em cada uma, tenta os valores de 1 a 9 em ordem. Um valor só é tentado se
não repete nenhum dos 20 vizinhos da casa. Não há inferência (forward checking,
AC-3) nem heurística (MRV, LCV): é a referência contra a qual as outras
abordagens serão comparadas.

A busca conta os nós expandidos e os retrocessos e mede o tempo de execução,
para que os experimentos possam comparar os algoritmos.
"""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from sudoku.board import CELLS, EMPTY, Board
from sudoku.csp import DIGITS, PEERS
from sudoku.solvers.base import SolveResult


@dataclass
class _Stats:
    """Contadores da busca, atualizados durante a recursão."""

    nodes: int = 0
    backtracks: int = 0


def _is_consistent(cells: list[int], index: int, value: int) -> bool:
    """Diz se colocar value na casa index não repete nenhum vizinho dela."""
    return all(cells[peer] != value for peer in PEERS[index])


def _search(cells: list[int], start: int, stats: _Stats) -> bool:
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
        stats.nodes += 1
        if _search(cells, index + 1, stats):
            return True
        cells[index] = EMPTY  # desfaz a atribuição e tenta o próximo valor
        stats.backtracks += 1
    return False


def solve_backtracking(grid: Board | str) -> SolveResult:
    """Resolve o Sudoku com backtracking ingênuo.

    Aceita um Board ou uma string de 81 caracteres (0 ou . para casa vazia).
    Devolve um SolveResult, cuja solução é None se o puzzle não tem solução.
    Entradas inválidas geram InvalidBoardError, como em Board.from_string.

    O puzzle recebido não é alterado: a busca trabalha numa cópia da grade e só
    preenche casas vazias, então as pistas originais nunca mudam.
    """
    board = Board.from_string(grid) if isinstance(grid, str) else grid
    started = perf_counter()  # como nos outros solvers, inclui a montagem da grade
    cells = [int(ch) for ch in board.to_string()]
    stats = _Stats()
    solved = _search(cells, 0, stats)
    elapsed = perf_counter() - started

    solution = "".join(map(str, cells)) if solved else None
    return SolveResult(solution, stats.nodes, stats.backtracks, elapsed)
