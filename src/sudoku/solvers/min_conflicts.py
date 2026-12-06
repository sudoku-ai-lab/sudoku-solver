
"""Busca local Min-Conflicts para Sudoku.

A representação mantém cada bloco 3x3 como uma permutação de 1 a 9.
As pistas são fixas e as casas restantes recebem os dígitos ausentes.
Os vizinhos são gerados por trocas entre casas livres do mesmo bloco.

A função objetivo conta pares repetidos em linhas e colunas.
"""

from __future__ import annotations

import random
from time import perf_counter

from sudoku.board import CELLS, DIGIT_CHARS, EMPTY_CHARS, Board, InvalidBoardError
from sudoku.csp import BOXES, COLS, ROWS
from sudoku.solvers.base import SolveResult
from sudoku.validation import is_valid_solution

DEFAULT_MAX_ITERATIONS = 50_000
DEFAULT_RESTARTS = 10


def count_conflicts(grid: Board | str) -> int:
    """Conta pares de valores iguais em linhas e colunas."""
    if isinstance(grid, str):
        if len(grid) != CELLS or any(
            value not in DIGIT_CHARS | EMPTY_CHARS for value in grid
        ):
            raise InvalidBoardError(
                "A grade precisa ter 81 caracteres entre 0-9 e ponto."
            )
        cells = [0 if value in EMPTY_CHARS else int(value) for value in grid]
    else:
        cells = [int(value) for value in grid.to_string()]

    conflicts = 0

    for unit in ROWS + COLS:
        values = [cells[index] for index in unit if cells[index] != 0]
        conflicts += sum(
            count * (count - 1) // 2
            for count in _frequencies(values).values()
        )

    return conflicts


def _frequencies(values: list[int]) -> dict[int, int]:
    frequencies: dict[int, int] = {}

    for value in values:
        frequencies[value] = frequencies.get(value, 0) + 1

    return frequencies


def _initialize(board: Board, rng: random.Random) -> list[int]:
    """Preenche cada bloco com os dígitos que faltam, sem alterar as pistas."""
    cells = [int(value) for value in board.to_string()]

    for box in BOXES:
        fixed = {cells[index] for index in box if cells[index] != 0}
        missing = [digit for digit in range(1, 10) if digit not in fixed]
        rng.shuffle(missing)

        empty_cells = [
            index for index in box if index not in board.givens
        ]

        for index, value in zip(empty_cells, missing, strict=True):
            cells[index] = value

    return cells


def _conflict_score(cells: list[int]) -> int:
    """Calcula os conflitos da grade completa."""
    score = 0

    for unit in ROWS + COLS:
        frequencies = _frequencies([cells[index] for index in unit])
        score += sum(
            count * (count - 1) // 2
            for count in frequencies.values()
        )

    return score


def solve_min_conflicts(
    grid: Board | str,
    *,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    max_restarts: int = DEFAULT_RESTARTS,
    seed: int | None = None,
) -> SolveResult:
    """Resolve um Sudoku por Min-Conflicts com limites e reinícios."""
    if max_iterations < 0 or max_restarts < 1:
        raise ValueError(
            "max_iterations deve ser >= 0 e max_restarts deve ser >= 1."
        )

    board = Board.from_string(grid) if isinstance(grid, str) else grid
    started = perf_counter()
    original = board.to_string()

    if "0" not in original:
        elapsed = perf_counter() - started
        if is_valid_solution(original, original):
            return SolveResult(
                original,
                0,
                0,
                elapsed,
                iterations=0,
                initial_conflicts=0,
                final_conflicts=0,
            )

        return SolveResult(
            None,
            0,
            0,
            elapsed,
            iterations=0,
            initial_conflicts=0,
            final_conflicts=0,
        )

    rng = random.Random(seed)

    mutable_by_box = [
        tuple(index for index in box if index not in board.givens)
        for box in BOXES
    ]

    nodes = 0
    iterations = 0
    initial_conflicts: int | None = None
    best_conflicts: int | None = None

    for restart in range(max_restarts):
        cells = _initialize(board, rng)
        score = _conflict_score(cells)

        if initial_conflicts is None:
            initial_conflicts = score

        if best_conflicts is None or score < best_conflicts:
            best_conflicts = score

        for _ in range(max_iterations + 1):
            if score == 0:
                candidate = "".join(map(str, cells))

                if is_valid_solution(original, candidate):
                    return SolveResult(
                        candidate,
                        nodes,
                        restart,
                        perf_counter() - started,
                        iterations=iterations,
                        initial_conflicts=initial_conflicts,
                        final_conflicts=0,
                    )

                break

            # O limite considera movimentos efetivamente realizados.
            if iterations >= max_iterations * max_restarts:
                break

            conflicted = [
                index
                for index in range(81)
                if index not in board.givens
                and any(
                    cells[index] == cells[peer]
                    for peer in _peers_in_row_col(index)
                )
            ]

            if not conflicted:
                break

            cell = rng.choice(conflicted)
            box_index = (cell // 27) * 3 + (cell % 9) // 3

            candidates = [
                other
                for other in mutable_by_box[box_index]
                if other != cell
            ]

            if not candidates:
                break

            best_score: int | None = None
            best_moves: list[int] = []

            for other in candidates:
                cells[cell], cells[other] = cells[other], cells[cell]

                candidate_score = _conflict_score(cells)

                cells[cell], cells[other] = cells[other], cells[cell]

                nodes += 1

                if best_score is None or candidate_score < best_score:
                    best_score = candidate_score
                    best_moves = [other]
                elif candidate_score == best_score:
                    best_moves.append(other)

            chosen = rng.choice(best_moves)
            cells[cell], cells[chosen] = cells[chosen], cells[cell]

            iterations += 1
            score = _conflict_score(cells)

            if best_conflicts is None or score < best_conflicts:
                best_conflicts = score

    return SolveResult(
        None,
        nodes,
        max_restarts,
        perf_counter() - started,
        iterations=iterations,
        initial_conflicts=initial_conflicts or 0,
        final_conflicts=best_conflicts or 0,
    )


def _peers_in_row_col(index: int) -> tuple[int, ...]:
    row, col = divmod(index, 9)

    return tuple(
        [row * 9 + other_col for other_col in range(9) if other_col != col]
        + [other_row * 9 + col for other_row in range(9) if other_row != row]
    )
