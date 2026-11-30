"""Validação de soluções.

Usada nos testes e nos experimentos para conferir, de forma independente dos
solvers, se uma resposta realmente resolve o puzzle.
"""

from __future__ import annotations

from sudoku.board import CELLS, DIGIT_CHARS, EMPTY_CHARS
from sudoku.csp import UNITS


def is_valid_solution(puzzle: str, solution: str) -> bool:
    """Diz se solution resolve puzzle.

    Uma solução é válida quando tem 81 dígitos de 1 a 9, respeita as 27
    restrições Alldiff (linhas, colunas e blocos) e mantém todas as pistas do
    puzzle original. Ambas as strings seguem o formato de Board.from_string.
    """
    if len(puzzle) != CELLS or len(solution) != CELLS:
        return False
    if any(ch not in DIGIT_CHARS for ch in solution):
        return False
    # Pistas originais: toda casa que não era vazia no puzzle tem o mesmo valor.
    if any(p not in EMPTY_CHARS and p != s for p, s in zip(puzzle, solution, strict=True)):
        return False
    return all({solution[i] for i in unit} == DIGIT_CHARS for unit in UNITS)
