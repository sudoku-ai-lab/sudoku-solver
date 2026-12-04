from __future__ import annotations

from collections.abc import Callable, Sequence

from sudoku.csp import SudokuCSP

CellSelector = Callable[[SudokuCSP, Sequence[int]], int]
ValueOrderer = Callable[[SudokuCSP, int], list[int]]


def select_first(csp: SudokuCSP, unassigned: Sequence[int]) -> int:
    return unassigned[0]


def select_mrv(csp: SudokuCSP, unassigned: Sequence[int]) -> int:
    return min(unassigned, key=lambda cell: (len(csp.domains[cell]), cell))


def order_ascending(csp: SudokuCSP, cell: int) -> list[int]:
    """Valores do domínio da casa em ordem crescente (sem heurística)."""
    return sorted(csp.domains[cell])


def lcv_impact(csp: SudokuCSP, cell: int, value: int) -> int:
    """Quantos vizinhos perderiam uma opção se a casa recebesse o valor.

    Cada vizinho que ainda tem o valor no domínio teria esse valor cortado,
    então o impacto é o número de opções eliminadas nos domínios vizinhos.
    """
    domains = csp.domains
    return sum(1 for neighbor in csp.neighbors[cell] if value in domains[neighbor])


def order_lcv(csp: SudokuCSP, cell: int) -> list[int]:
    """Heurística do valor menos restritivo (LCV, AIMA seção 5.3.1).

    Ordena os valores do domínio da casa pelo impacto nos vizinhos, do menor
    para o maior: primeiro tenta o valor que deixa mais opções livres para o
    resto da grade. Empates ficam com o menor valor, para a busca continuar
    determinística. Os domínios não são alterados.
    """
    return sorted(csp.domains[cell], key=lambda value: (lcv_impact(csp, cell, value), value))
