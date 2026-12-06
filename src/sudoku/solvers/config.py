"""Configurações dos solvers CSP (tarefa #12).

Uma configuração combina três escolhas independentes:

- inferência: nenhuma (backtracking puro), forward checking ou AC-3;
- MRV: escolher a casa com menos valores restantes, em vez da primeira vazia;
- LCV: tentar primeiro o valor menos restritivo, em vez da ordem crescente.

SolverConfig descreve a combinação e build_solver monta o solver
correspondente. As configurações com inferência reaproveitam a mesma busca
(DomainSearch), trocando só a função de inferência e as heurísticas; o
backtracking puro continua sendo o baseline de backtracking.py.

MRV e LCV dependem dos domínios cortados pela inferência. Sem inferência os
domínios das casas vazias nunca diminuem, então o MRV escolheria sempre a
primeira casa e o LCV não teria o que comparar. Por isso essas combinações
são recusadas, em vez de rodar algo que parece diferente do baseline sem ser.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from itertools import product

from sudoku.board import Board
from sudoku.heuristics import (
    CellSelector,
    ValueOrderer,
    order_ascending,
    order_lcv,
    select_first,
    select_mrv,
)
from sudoku.inference import Inference, ac3, forward_check
from sudoku.solvers.backtracking import solve_backtracking
from sudoku.solvers.base import Solver, SolveResult
from sudoku.solvers.csp_search import search_csp

NO_INFERENCE = "none"
FORWARD_CHECKING = "forward-checking"
AC3 = "ac3"

# Para cada inferência: a função e se a propagação inicial parte de todas as
# casas (AC-3 revisa todos os arcos) ou só das pistas (forward checking).
_INFERENCES: dict[str, tuple[Inference, bool]] = {
    FORWARD_CHECKING: (forward_check, False),
    AC3: (ac3, True),
}

INFERENCES = (NO_INFERENCE, FORWARD_CHECKING, AC3)
BACKTRACKING = "backtracking"  # nome da configuração sem inferência nem heurísticas


@dataclass(frozen=True)
class SolverConfig:
    """Combinação de técnicas usada por um solver.

    Atributos:
        inference: "none", "forward-checking" ou "ac3".
        mrv: usa a heurística MRV para escolher a próxima casa.
        lcv: usa a heurística LCV para ordenar os valores.

    Gera ValueError se a inferência não existir ou se MRV/LCV forem pedidos
    sem inferência (ver a docstring do módulo).
    """

    inference: str = NO_INFERENCE
    mrv: bool = False
    lcv: bool = False

    def __post_init__(self) -> None:
        if self.inference not in INFERENCES:
            options = ", ".join(INFERENCES)
            raise ValueError(f"inferência desconhecida {self.inference!r}; use uma de: {options}.")
        if self.inference == NO_INFERENCE and (self.mrv or self.lcv):
            raise ValueError(
                "MRV e LCV precisam de inferência (forward-checking ou ac3): "
                "sem ela os domínios não diminuem e as heurísticas não têm efeito."
            )

    @property
    def name(self) -> str:
        """Nome da configuração, como em SOLVERS e na opção --algorithm.

        Exemplos: "backtracking", "ac3", "forward-checking-mrv-lcv".
        """
        if self.inference == NO_INFERENCE:
            return BACKTRACKING
        parts = [self.inference]
        if self.mrv:
            parts.append("mrv")
        if self.lcv:
            parts.append("lcv")
        return "-".join(parts)

    @classmethod
    def from_name(cls, name: str) -> SolverConfig:
        """Lê uma configuração a partir do nome (o inverso de name).

        Gera ValueError se o nome não corresponder a nenhuma configuração.
        """
        for config in CONFIGS:
            if config.name == name:
                return config
        options = ", ".join(config.name for config in CONFIGS)
        raise ValueError(f"configuração desconhecida {name!r}; use uma de: {options}.")


def _all_configs() -> tuple[SolverConfig, ...]:
    """Todas as combinações válidas, do baseline às mais completas."""
    configs = [SolverConfig()]
    for inference, mrv, lcv in product((FORWARD_CHECKING, AC3), (False, True), (False, True)):
        configs.append(SolverConfig(inference, mrv, lcv))
    return tuple(configs)


# As 9 configurações disponíveis: backtracking puro e as 8 combinações de
# {forward checking, AC-3} com MRV e LCV ligados ou desligados.
CONFIGS = _all_configs()


@dataclass(frozen=True)
class SearchParts:
    inference: Inference
    start_from_all_cells: bool
    select_cell: CellSelector
    order_values: ValueOrderer


def search_parts(config: SolverConfig) -> SearchParts:
    if config.inference == NO_INFERENCE:
        raise ValueError("o backtracking puro não usa a busca com domínios.")
    inference, start_from_all_cells = _INFERENCES[config.inference]
    return SearchParts(
        inference,
        start_from_all_cells,
        select_mrv if config.mrv else select_first,
        order_lcv if config.lcv else order_ascending,
    )


@cache
def build_solver(config: SolverConfig) -> Solver:
    """Devolve o solver da configuração, com a interface comum dos solvers.

    O resultado é guardado em cache: a mesma configuração sempre devolve o
    mesmo objeto, então os solvers podem ser comparados por identidade.
    """
    if config.inference == NO_INFERENCE:
        return solve_backtracking

    parts = search_parts(config)
    inference, start_from_all_cells = parts.inference, parts.start_from_all_cells
    select_cell, order_values = parts.select_cell, parts.order_values

    def solver(grid: Board | str) -> SolveResult:
        return search_csp(
            grid,
            inference,
            select_cell,
            order_values,
            start_from_all_cells=start_from_all_cells,
        )

    solver.__name__ = solver.__qualname__ = "solve_" + config.name.replace("-", "_")
    solver.__doc__ = f"Resolve o Sudoku com a configuração {config.name!r}."
    return solver


def solve(grid: Board | str, config: SolverConfig | str | None = None) -> SolveResult:
    """Resolve o Sudoku com a configuração dada (objeto ou nome).

    Sem configuração, usa o backtracking puro.
    """
    if config is None:
        config = SolverConfig()
    elif isinstance(config, str):
        config = SolverConfig.from_name(config)
    return build_solver(config)(grid)
