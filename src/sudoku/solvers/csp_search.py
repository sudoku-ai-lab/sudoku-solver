from __future__ import annotations

from time import perf_counter

from sudoku.board import Board
from sudoku.csp import SudokuCSP
from sudoku.heuristics import (
    CellSelector,
    ValueOrderer,
    order_ascending,
    order_lcv,
    select_first,
    select_mrv,
)
from sudoku.inference import (
    Inference,
    Trail,
    ac3,
    forward_check,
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


def _solve(
    grid: Board | str,
    inference: Inference,
    select_cell: CellSelector = select_first,
    order_values: ValueOrderer = order_ascending,
    *,
    start_from_all_cells: bool = False,
) -> SolveResult:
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


def solve_forward_checking(grid: Board | str) -> SolveResult:
    return _solve(grid, forward_check)


def solve_ac3(grid: Board | str) -> SolveResult:
    return _solve(grid, ac3, start_from_all_cells=True)


def solve_forward_checking_mrv(grid: Board | str) -> SolveResult:
    return _solve(grid, forward_check, select_mrv)


def solve_ac3_mrv(grid: Board | str) -> SolveResult:
    return _solve(grid, ac3, select_mrv, start_from_all_cells=True)


def solve_forward_checking_mrv_lcv(grid: Board | str) -> SolveResult:
    return _solve(grid, forward_check, select_mrv, order_lcv)


def solve_ac3_mrv_lcv(grid: Board | str) -> SolveResult:
    return _solve(grid, ac3, select_mrv, order_lcv, start_from_all_cells=True)
