"""Testes dos scripts de análise e geração de gráficos em experiments/."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import pytest

from sudoku.benchmark.runner import COLUMNS

REPO_ROOT = Path(__file__).resolve().parents[1]
ANALYZE_PATH = REPO_ROOT / "experiments" / "analyze_benchmark.py"
RUN_SUITE_PATH = REPO_ROOT / "experiments" / "run_suite.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _write_sample_csv(path: Path) -> None:
    sample_rows = [
        {
            "dataset": "easy50",
            "puzzle_id": "easy50-001",
            "difficulty": "easy",
            "clues": "32",
            "algorithm": "backtracking",
            "repetition": "1",
            "seed": "10",
            "status": "solved",
            "elapsed": "0.0020",
            "nodes": "120",
            "backtracks": "71",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "easy50",
            "puzzle_id": "easy50-001",
            "difficulty": "easy",
            "clues": "32",
            "algorithm": "forward-checking-mrv",
            "repetition": "1",
            "seed": "10",
            "status": "solved",
            "elapsed": "0.0008",
            "nodes": "49",
            "backtracks": "0",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "easy50",
            "puzzle_id": "easy50-001",
            "difficulty": "easy",
            "clues": "32",
            "algorithm": "ac3-mrv-lcv",
            "repetition": "1",
            "seed": "10",
            "status": "solved",
            "elapsed": "0.0035",
            "nodes": "49",
            "backtracks": "0",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "easy50",
            "puzzle_id": "easy50-001",
            "difficulty": "easy",
            "clues": "32",
            "algorithm": "min-conflicts",
            "repetition": "1",
            "seed": "10",
            "status": "solved",
            "elapsed": "0.0500",
            "nodes": "800",
            "backtracks": "0",
            "iterations": "25",
            "initial_conflicts": "12",
            "final_conflicts": "0",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "easy50",
            "puzzle_id": "easy50-001",
            "difficulty": "easy",
            "clues": "32",
            "algorithm": "ortools",
            "repetition": "1",
            "seed": "10",
            "status": "solved",
            "elapsed": "0.0015",
            "nodes": "0",
            "backtracks": "0",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "hardest",
            "puzzle_id": "hardest-001",
            "difficulty": "very-hard",
            "clues": "22",
            "algorithm": "backtracking",
            "repetition": "1",
            "seed": "20",
            "status": "timeout",
            "elapsed": "",
            "nodes": "",
            "backtracks": "",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "hardest",
            "puzzle_id": "hardest-001",
            "difficulty": "very-hard",
            "clues": "22",
            "algorithm": "forward-checking-mrv",
            "repetition": "1",
            "seed": "20",
            "status": "solved",
            "elapsed": "0.0040",
            "nodes": "64",
            "backtracks": "5",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "hardest",
            "puzzle_id": "hardest-001",
            "difficulty": "very-hard",
            "clues": "22",
            "algorithm": "ac3-mrv-lcv",
            "repetition": "1",
            "seed": "20",
            "status": "solved",
            "elapsed": "0.0080",
            "nodes": "61",
            "backtracks": "2",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "hardest",
            "puzzle_id": "hardest-001",
            "difficulty": "very-hard",
            "clues": "22",
            "algorithm": "min-conflicts",
            "repetition": "1",
            "seed": "20",
            "status": "unsolved",
            "elapsed": "1.2000",
            "nodes": "50000",
            "backtracks": "10",
            "iterations": "500000",
            "initial_conflicts": "20",
            "final_conflicts": "4",
            "timeout_limit": "2.0",
            "error": "",
        },
        {
            "dataset": "hardest",
            "puzzle_id": "hardest-001",
            "difficulty": "very-hard",
            "clues": "22",
            "algorithm": "ortools",
            "repetition": "1",
            "seed": "20",
            "status": "solved",
            "elapsed": "0.0050",
            "nodes": "42",
            "backtracks": "3",
            "iterations": "",
            "initial_conflicts": "",
            "final_conflicts": "",
            "timeout_limit": "2.0",
            "error": "",
        },
    ]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(sample_rows)


def test_analyze_benchmark_summarizes_and_generates_figures(tmp_path):
    pytest.importorskip("matplotlib")
    analyze = _load_module("analyze_benchmark", ANALYZE_PATH)

    csv_path = tmp_path / "bench.csv"
    _write_sample_csv(csv_path)
    figures_dir = tmp_path / "figures"

    rows = analyze.load_rows([csv_path])
    assert len(rows) == 10
    assert analyze.ordered_algorithms(rows) == [
        "backtracking",
        "forward-checking-mrv",
        "ac3-mrv-lcv",
        "min-conflicts",
        "ortools",
    ]
    assert analyze.ordered_slices(rows) == [("easy50", "easy"), ("hardest", "very-hard")]

    bt_summary = analyze.summarize_algorithm(rows, "backtracking")
    assert (bt_summary.solved, bt_summary.timeouts, bt_summary.total) == (1, 1, 2)
    assert bt_summary.success_rate == pytest.approx(50.0)

    exit_code = analyze.main([str(csv_path), "--output-dir", str(figures_dir)])
    assert exit_code == 0

    expected_pngs = [
        "01_tempo_execucao.png",
        "02_taxa_sucesso.png",
        "03_metricas_busca_csp.png",
        "04_desempenho_por_dificuldade.png",
        "05_limitacoes_e_tradeoffs.png",
    ]
    for name in expected_pngs:
        png = figures_dir / name
        assert png.is_file()
        assert png.read_bytes()[:4] == b"\x89PNG"

    summary_md = (figures_dir / "resumo_benchmark.md").read_text(encoding="utf-8")
    assert "`forward-checking-mrv`" in summary_md
    assert "`ortools`" in summary_md


def test_analyze_benchmark_rejects_invalid_or_empty_csv(tmp_path):
    pytest.importorskip("matplotlib")
    analyze = _load_module("analyze_benchmark", ANALYZE_PATH)

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("col1,col2\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="colunas"):
        analyze.load_rows([bad_csv])

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text(",".join(COLUMNS) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="nenhuma execução"):
        analyze.load_rows([empty_csv])

    assert analyze.main([str(tmp_path / "nao-existe.csv")]) == 2


def test_run_suite_stratifies_kaggle_sample_by_difficulty():
    run_suite = _load_module("run_suite", RUN_SUITE_PATH)
    datasets = run_suite.build_datasets(
        data_dir=REPO_ROOT / "datasets",
        top95_limit=5,
        kaggle_per_level=2,
    )
    by_name = {ds.name: ds for ds in datasets}
    assert len(by_name["easy50"].puzzles) == 50
    assert len(by_name["top95"].puzzles) == 5
    assert len(by_name["hardest"].puzzles) == 11
    kaggle_levels = [p.difficulty for p in by_name["kaggle-sample"].puzzles]
    assert kaggle_levels.count("easy") == 2
    assert kaggle_levels.count("medium") == 2
    assert kaggle_levels.count("hard") == 2
