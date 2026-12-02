from __future__ import annotations

from collections import deque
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


def revise(csp: SudokuCSP, cell: int, neighbor: int, trail: Trail) -> bool:
    if len(csp.domains[neighbor]) != 1:
        return False
    (value,) = csp.domains[neighbor]
    if value not in csp.domains[cell]:
        return False
    remove_value(csp, cell, value, trail)
    return True


def ac3(csp: SudokuCSP, changed: Iterable[int], trail: Trail) -> bool:
    queue = deque((neighbor, cell) for cell in changed for neighbor in csp.neighbors[cell])
    while queue:
        cell, neighbor = queue.popleft()
        if revise(csp, cell, neighbor, trail):
            if not csp.domains[cell]:
                return False
            queue.extend((other, cell) for other in csp.neighbors[cell] if other != neighbor)
    return True
