from __future__ import annotations

from collections.abc import Callable, Iterable

from sudoku.csp import SudokuCSP

Trail = list[tuple[int, int]]
Inference = Callable[[SudokuCSP, Iterable[int], Trail], bool]


def remove_value(csp: SudokuCSP, cell: int, value: int, trail: Trail) -> None:
    csp.domains[cell].remove(value)
    trail.append((cell, value))


def restore_domains(csp: SudokuCSP, trail: Trail) -> None:
    while trail:
        cell, value = trail.pop()
        csp.domains[cell].add(value)


def forward_check(csp: SudokuCSP, assigned: Iterable[int], trail: Trail) -> bool:
    for cell in assigned:
        (value,) = csp.domains[cell]
        for neighbor in csp.neighbors[cell]:
            if value in csp.domains[neighbor]:
                remove_value(csp, neighbor, value, trail)
                if not csp.domains[neighbor]:
                    return False
    return True
