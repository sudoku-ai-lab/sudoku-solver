from __future__ import annotations

from collections.abc import Callable, Sequence

from sudoku.csp import SudokuCSP

CellSelector = Callable[[SudokuCSP, Sequence[int]], int]


def select_first(csp: SudokuCSP, unassigned: Sequence[int]) -> int:
    return unassigned[0]


def select_mrv(csp: SudokuCSP, unassigned: Sequence[int]) -> int:
    return min(unassigned, key=lambda cell: (len(csp.domains[cell]), cell))
