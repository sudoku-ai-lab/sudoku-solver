"""Busca com domínios, compartilhada por todas as configurações com inferência.

DomainSearch é um backtracking que guarda o domínio de cada casa e, a cada
atribuição, chama uma função de inferência (forward checking ou AC-3) para
cortar valores dos vizinhos. A escolha da próxima casa e a ordem dos valores
também são funções recebidas (MRV, LCV ou as ordens padrão), então a mesma
busca serve a qualquer combinação. As configurações prontas ficam em config.py.
"""

from __future__ import annotations

from time import perf_counter

from sudoku.board import Board
from sudoku.csp import SudokuCSP
from sudoku.heuristics import (
    CellSelector,
    ValueOrderer,
    order_ascending,
    select_first,
)
from sudoku.inference import (
    Inference,
    Trail,
    remove_value,
    restore_domains,
)
from sudoku.solvers.base import SolveResult


class DomainSearch:
    def __init__(
        self,
        csp: SudokuCSP,
        inference: Inference,
        select_cell: CellSelector = select_first,
        order_values: ValueOrderer = order_ascending,
        *,
        start_from_all_cells: bool = False,
    ) -> None:
        self.csp = csp
        self.inference = inference
        self.select_cell = select_cell
        self.order_values = order_values
        self.filled = [cell for cell in csp.variables if len(csp.domains[cell]) == 1]
        self.start = csp.variables if start_from_all_cells else self.filled
        self.unassigned = [cell for cell in csp.variables if len(csp.domains[cell]) > 1]
        self.nodes = 0
        self.backtracks = 0

    def run(self) -> bool:
        return self.inference(self.csp, self.start, []) and self._search()

    def _search(self) -> bool:
        if not self.unassigned:
            return True
        cell = self.select_cell(self.csp, self.unassigned)
        position = self.unassigned.index(cell)
        del self.unassigned[position]
        for value in self.order_values(self.csp, cell):
            trail: Trail = []
            self._assign(cell, value, trail)
            if self.inference(self.csp, (cell,), trail) and self._search():
                return True
            restore_domains(self.csp, trail)
            self.backtracks += 1
        self.unassigned.insert(position, cell)
        return False

    def _assign(self, cell: int, value: int, trail: Trail) -> None:
        for other in self.csp.domains[cell] - {value}:
            remove_value(self.csp, cell, other, trail)
        self.nodes += 1


def search_csp(
    grid: Board | str,
    inference: Inference,
    select_cell: CellSelector = select_first,
    order_values: ValueOrderer = order_ascending,
    *,
    start_from_all_cells: bool = False,
) -> SolveResult:
    """Resolve o Sudoku com a busca em domínios e devolve o SolveResult.

    Aceita um Board ou uma string de 81 caracteres. A grade recebida não é
    alterada. O tempo medido inclui a montagem do CSP e a propagação inicial.
    """
    board = Board.from_string(grid) if isinstance(grid, str) else grid

    started = perf_counter()
    csp = SudokuCSP(board)
    search = DomainSearch(
        csp, inference, select_cell, order_values, start_from_all_cells=start_from_all_cells
    )
    solved = search.run()
    elapsed = perf_counter() - started

    solution = None
    if solved:
        solution = "".join(str(value) for cell in csp.variables for value in csp.domains[cell])
    return SolveResult(solution, search.nodes, search.backtracks, elapsed)
