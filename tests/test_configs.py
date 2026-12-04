"""Testes da integração das configurações CSP (tarefa #12)."""

import pytest

from sudoku.solvers import (
    CONFIGS,
    SOLVERS,
    SolverConfig,
    build_solver,
    solve,
    solve_backtracking,
)
from sudoku.solvers.config import AC3, FORWARD_CHECKING, NO_INFERENCE
from sudoku.validation import is_valid_solution

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
CLASSIC_SOL = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
NO_SOLUTION = "1.345678." + "........2" + "........9" + "." * 54

EXPECTED_NAMES = {
    "backtracking",
    "forward-checking",
    "forward-checking-mrv",
    "forward-checking-lcv",
    "forward-checking-mrv-lcv",
    "ac3",
    "ac3-mrv",
    "ac3-lcv",
    "ac3-mrv-lcv",
}


# --- Configurações disponíveis e selecionáveis ------------------------------------


def test_every_combination_is_available():
    assert {config.name for config in CONFIGS} == EXPECTED_NAMES
    assert len(CONFIGS) == len(EXPECTED_NAMES)


def test_every_configuration_is_registered_in_solvers():
    assert set(SOLVERS) == EXPECTED_NAMES
    for config in CONFIGS:
        assert SOLVERS[config.name] is build_solver(config)


def test_default_configuration_is_pure_backtracking():
    config = SolverConfig()

    assert (config.inference, config.mrv, config.lcv) == (NO_INFERENCE, False, False)
    assert config.name == "backtracking"
    assert build_solver(config) is solve_backtracking


@pytest.mark.parametrize(
    ("config", "name"),
    [
        (SolverConfig(FORWARD_CHECKING), "forward-checking"),
        (SolverConfig(AC3, mrv=True), "ac3-mrv"),
        (SolverConfig(FORWARD_CHECKING, lcv=True), "forward-checking-lcv"),
        (SolverConfig(AC3, mrv=True, lcv=True), "ac3-mrv-lcv"),
    ],
)
def test_name_describes_the_techniques(config, name):
    assert config.name == name


@pytest.mark.parametrize("config", CONFIGS, ids=lambda config: config.name)
def test_name_round_trips(config):
    assert SolverConfig.from_name(config.name) == config


def test_unknown_name_is_rejected():
    with pytest.raises(ValueError, match="configuração desconhecida"):
        SolverConfig.from_name("dfs")


def test_unknown_inference_is_rejected():
    with pytest.raises(ValueError, match="inferência desconhecida"):
        SolverConfig("arc-consistency")


@pytest.mark.parametrize(("mrv", "lcv"), [(True, False), (False, True), (True, True)])
def test_heuristics_without_inference_are_rejected(mrv, lcv):
    with pytest.raises(ValueError, match="precisam de inferência"):
        SolverConfig(NO_INFERENCE, mrv=mrv, lcv=lcv)


def test_configurations_are_immutable_and_hashable():
    config = SolverConfig(AC3, mrv=True)

    with pytest.raises(AttributeError):
        config.mrv = False  # type: ignore[misc]
    assert {config: 1}[SolverConfig(AC3, mrv=True)] == 1


def test_build_solver_reuses_the_same_function():
    assert build_solver(SolverConfig(AC3, lcv=True)) is build_solver(SolverConfig(AC3, lcv=True))


def test_built_solvers_have_descriptive_names():
    assert build_solver(SolverConfig(AC3, mrv=True, lcv=True)).__name__ == "solve_ac3_mrv_lcv"


# --- Todas as configurações devolvem resultados válidos -------------------------


@pytest.mark.parametrize("config", CONFIGS, ids=lambda config: config.name)
def test_every_configuration_returns_a_valid_solution(config):
    result = solve(CLASSIC, config)

    assert result.solution == CLASSIC_SOL
    assert is_valid_solution(CLASSIC, result.solution)
    assert result.nodes == CLASSIC.count("0") + result.backtracks


@pytest.mark.parametrize("config", CONFIGS, ids=lambda config: config.name)
def test_every_configuration_reports_no_solution(config):
    result = solve(NO_SOLUTION, config)

    assert result.solution is None
    assert result.nodes == result.backtracks


def test_solve_accepts_a_name():
    by_name = solve(CLASSIC, "ac3-mrv-lcv")
    by_config = solve(CLASSIC, SolverConfig(AC3, mrv=True, lcv=True))

    assert by_name.solution == by_config.solution == CLASSIC_SOL
    assert (by_name.nodes, by_name.backtracks) == (by_config.nodes, by_config.backtracks)


def test_solve_without_configuration_uses_backtracking():
    default = solve(CLASSIC)
    baseline = solve_backtracking(CLASSIC)

    assert (default.nodes, default.backtracks) == (baseline.nodes, baseline.backtracks)


def test_lcv_alone_changes_the_search():
    plain = solve(CLASSIC, "forward-checking")
    with_lcv = solve(CLASSIC, "forward-checking-lcv")

    assert with_lcv.solution == plain.solution
    assert with_lcv.nodes != plain.nodes


# --- Métricas padronizadas -------------------------------------------------------


@pytest.mark.parametrize("config", CONFIGS, ids=lambda config: config.name)
def test_metrics_have_the_same_shape_for_every_configuration(config):
    metrics = solve(CLASSIC, config).metrics()

    assert list(metrics) == ["success", "nodes", "backtracks", "elapsed"]
    assert metrics["success"] is True
    assert isinstance(metrics["nodes"], int)
    assert isinstance(metrics["backtracks"], int)
    assert isinstance(metrics["elapsed"], float)
    assert metrics["elapsed"] > 0


def test_metrics_report_failure():
    assert solve(NO_SOLUTION, "ac3").metrics()["success"] is False
