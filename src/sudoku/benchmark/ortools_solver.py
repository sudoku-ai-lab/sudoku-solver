"""Solver externo de referência usando Google OR-Tools (CP-SAT).

Este módulo é opcional e depende do extra ``experiments`` (pacote ``ortools``).
Ele não faz parte dos solvers próprios do projeto em ``sudoku.solvers``: serve
apenas como referência externa para contextualizar o benchmark.

A modelagem usa as mesmas 81 variáveis (domínio de 1 a 9, fixado nas pistas)
e as 27 restrições ``Alldiff`` pré-calculadas em ``sudoku.csp.UNITS``.
"""

from __future__ import annotations

import importlib.util
from time import perf_counter
from types import ModuleType

from sudoku.board import EMPTY, Board
from sudoku.csp import SIZE, UNITS
from sudoku.solvers.base import SolveResult
from sudoku.validation import is_valid_solution

DEFAULT_NUM_WORKERS = 1


def has_ortools() -> bool:
    """Diz se o pacote opcional ``ortools`` está disponível no ambiente."""
    return importlib.util.find_spec("ortools") is not None


def _require_cp_model() -> ModuleType:
    """Importa ``ortools.sat.python.cp_model`` sob demanda."""
    try:
        from ortools.sat.python import cp_model
    except ModuleNotFoundError as error:
        raise ModuleNotFoundError(
            "OR-Tools não está instalado; instale o extra de experimentos "
            'com `pip install -e ".[experiments]"`.'
        ) from error
    return cp_model


def solve_ortools(
    grid: Board | str,
    *,
    seed: int | None = None,
    num_workers: int = DEFAULT_NUM_WORKERS,
    time_limit: float | None = None,
) -> SolveResult:
    """Resolve o Sudoku com OR-Tools CP-SAT e devolve um ``SolveResult``.

    Aceita um ``Board`` ou uma string de 81 caracteres (``0`` ou ``.`` para
    casas vazias), sem alterar o tabuleiro recebido. Entradas inválidas geram
    ``InvalidBoardError``, e a ausência do pacote ``ortools`` gera
    ``ModuleNotFoundError``.

    Nos campos de ``SolveResult``, ``nodes`` registra o número de ramificações
    (``num_branches``) e ``backtracks`` registra o número de conflitos
    (``num_conflicts``) reportados pelo ``CpSolver``.
    """
    if num_workers < 1:
        raise ValueError("num_workers deve ser >= 1.")
    if time_limit is not None and time_limit <= 0:
        raise ValueError("time_limit deve ser > 0.")

    cp_model = _require_cp_model()
    board = Board.from_string(grid) if isinstance(grid, str) else grid
    original = board.to_string()
    values = [int(ch) for ch in original]

    started = perf_counter()
    model = cp_model.CpModel()
    cells = [
        model.new_int_var(1, SIZE, f"cell_{index}")
        if value == EMPTY
        else model.new_int_var(value, value, f"cell_{index}")
        for index, value in enumerate(values)
    ]
    for unit in UNITS:
        model.add_all_different([cells[index] for index in unit])

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = num_workers
    if seed is not None:
        # SatParameters.random_seed espera um int32 com sinal; derive_seed gera uint32.
        solver.parameters.random_seed = seed & 0x7FFF_FFFF
    if time_limit is not None:
        solver.parameters.max_time_in_seconds = time_limit

    status = solver.solve(model)
    elapsed = perf_counter() - started
    nodes = int(solver.num_branches)
    backtracks = int(solver.num_conflicts)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return SolveResult(None, nodes, backtracks, elapsed)

    solution = "".join(str(solver.value(cell)) for cell in cells)
    if not is_valid_solution(original, solution):
        raise RuntimeError("a solução devolvida pelo OR-Tools não resolve o puzzle.")
    return SolveResult(solution, nodes, backtracks, elapsed)
