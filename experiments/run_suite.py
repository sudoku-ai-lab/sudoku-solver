"""Executa a suíte balanceada de experimentos e gera os gráficos de análise.

Carrega os conjuntos públicos do projeto (``easy50``, ``top95``, ``hardest`` e
uma amostra estratificada por dificuldade de ``kaggle-sample``), executa os
algoritmos com o motor oficial de benchmark e gera as figuras em
``experiments/figures/``.

Uso típico:
    python experiments/run_suite.py
    python experiments/run_suite.py --timeout 2.0 --top95-limit 30 --kaggle-per-level 30
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import ModuleType

from sudoku.benchmark.algorithms import select_algorithms
from sudoku.benchmark.runner import (
    build_metadata,
    run_benchmark,
    summarize,
    write_metadata,
    write_rows,
)
from sudoku.datasets import DEFAULT_ROOT, LoadedDataset, Puzzle, load_dataset

REPO_ROOT = DEFAULT_ROOT.parent
DEFAULT_RESULTS_DIR = REPO_ROOT / "experiments" / "results"
DEFAULT_FIGURES_DIR = REPO_ROOT / "experiments" / "figures"
ANALYZE_SCRIPT = Path(__file__).resolve().with_name("analyze_benchmark.py")


def _load_analyze_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("analyze_benchmark", ANALYZE_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"não foi possível carregar {ANALYZE_SCRIPT}.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _stratify_kaggle(dataset: LoadedDataset, per_level: int | None) -> LoadedDataset:
    if per_level is None:
        return dataset
    selected: list[Puzzle] = []
    counts: dict[str, int] = {}
    for puzzle in dataset.puzzles:
        count = counts.get(puzzle.difficulty, 0)
        if count < per_level:
            selected.append(puzzle)
            counts[puzzle.difficulty] = count + 1
    return replace(dataset, puzzles=tuple(selected))


def build_datasets(
    *,
    data_dir: Path,
    top95_limit: int | None,
    kaggle_per_level: int | None,
) -> list[LoadedDataset]:
    """Monta os conjuntos preservando todas as faixas de dificuldade."""
    easy50 = load_dataset("easy50", data_dir)
    top95 = load_dataset("top95", data_dir)
    if top95_limit is not None:
        top95 = replace(top95, puzzles=top95.puzzles[:top95_limit])
    hardest = load_dataset("hardest", data_dir)
    kaggle = _stratify_kaggle(load_dataset("kaggle-sample", data_dir), kaggle_per_level)
    return [easy50, kaggle, top95, hardest]


def build_parser() -> argparse.ArgumentParser:
    """Monta o parser de linha de comando da suíte de experimentos."""
    parser = argparse.ArgumentParser(
        prog="python experiments/run_suite.py",
        description="Roda o benchmark balanceado por dificuldade e gera os gráficos.",
    )
    parser.add_argument(
        "-a",
        "--algorithms",
        nargs="+",
        default=["all"],
        help="algoritmos a executar (padrão: all)",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=2.0,
        help="limite de tempo por execução em segundos (padrão: 2.0)",
    )
    parser.add_argument(
        "-r",
        "--repeat",
        type=int,
        default=1,
        help="repetições por puzzle (padrão: 1)",
    )
    parser.add_argument(
        "-s",
        "--seed",
        type=int,
        default=0,
        help="semente base (padrão: 0)",
    )
    parser.add_argument(
        "--top95-limit",
        type=int,
        default=30,
        help="quantidade de puzzles de top95 (padrão: 30; use 0 para todos)",
    )
    parser.add_argument(
        "--kaggle-per-level",
        type=int,
        default=30,
        help="puzzles por faixa em kaggle-sample (padrão: 30; use 0 para todos)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_ROOT,
        help="pasta datasets/ do projeto",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=DEFAULT_RESULTS_DIR,
        help="pasta de saída do CSV e JSON",
    )
    parser.add_argument(
        "--figures-dir",
        type=Path,
        default=DEFAULT_FIGURES_DIR,
        help="pasta de saída das figuras",
    )
    parser.add_argument(
        "--name",
        default="suite-benchmark",
        help="nome base dos arquivos de resultado (padrão: suite-benchmark)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Executa o benchmark e gera os gráficos correspondentes."""
    args = build_parser().parse_args(argv)
    top95_limit = None if args.top95_limit == 0 else args.top95_limit
    kaggle_per_level = None if args.kaggle_per_level == 0 else args.kaggle_per_level

    algorithms = select_algorithms(args.algorithms)
    datasets = build_datasets(
        data_dir=args.data_dir,
        top95_limit=top95_limit,
        kaggle_per_level=kaggle_per_level,
    )

    started = datetime.now()
    args.results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.results_dir / f"{args.name}.csv"
    json_path = args.results_dir / f"{args.name}.json"

    rows = []
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        stream = run_benchmark(
            datasets,
            algorithms,
            timeout=args.timeout,
            repeat=args.repeat,
            seed=args.seed,
        )
        for row in write_rows(stream, file):
            rows.append(row)

    metadata = build_metadata(
        datasets,
        algorithms,
        timeout=args.timeout,
        repeat=args.repeat,
        seed=args.seed,
        started=started,
        finished=datetime.now(),
        repo=REPO_ROOT,
        rows=len(rows),
    )
    write_metadata(metadata, json_path)
    print(summarize(rows))

    analyze = _load_analyze_module()
    analyzed_rows = analyze.load_rows([csv_path])
    generated = analyze.generate_all(analyzed_rows, args.figures_dir)
    print(f"\nresultados em {csv_path}\nregistro da rodada em {json_path}")
    for path in generated:
        print(f"figura/resumo: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
