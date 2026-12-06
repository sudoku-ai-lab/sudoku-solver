from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from sudoku.benchmark.algorithms import default_algorithms, select_algorithms
from sudoku.benchmark.runner import (
    build_metadata,
    run_benchmark,
    summarize,
    write_metadata,
    write_rows,
)
from sudoku.datasets import CATALOG, DEFAULT_ROOT, LoadedDataset, load_dataset

REPO_ROOT = DEFAULT_ROOT.parent
DEFAULT_OUTPUT = REPO_ROOT / "experiments" / "results"
DEFAULT_TIMEOUT = 10.0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sudoku.benchmark",
        description="Roda os algoritmos nos mesmos puzzles e salva as métricas em CSV.",
    )
    parser.add_argument(
        "-d",
        "--datasets",
        nargs="+",
        default=list(CATALOG),
        metavar="NOME",
        help=f"conjuntos de puzzles (padrão: todos: {', '.join(CATALOG)})",
    )
    parser.add_argument(
        "-a",
        "--algorithms",
        nargs="+",
        default=["all"],
        metavar="NOME",
        help=f"algoritmos (padrão: all = {', '.join(default_algorithms())})",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"limite de tempo por execução, em segundos (padrão: {DEFAULT_TIMEOUT:g})",
    )
    parser.add_argument(
        "-r", "--repeat", type=int, default=1, help="repetições de cada execução (padrão: 1)"
    )
    parser.add_argument(
        "-s",
        "--seed",
        type=int,
        default=0,
        help="semente base do Min-Conflicts e do OR-Tools (padrão: 0)",
    )
    parser.add_argument(
        "-n", "--limit", type=int, help="usa só os N primeiros puzzles de cada conjunto"
    )
    parser.add_argument(
        "--data-dir", type=Path, default=DEFAULT_ROOT, help="pasta datasets/ do projeto"
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="pasta dos resultados (padrão: experiments/results)",
    )
    parser.add_argument("--name", help="nome da rodada (padrão: benchmark-<data e hora>)")
    parser.add_argument("-q", "--quiet", action="store_true", help="não mostra o progresso")
    return parser


def _load(names: Sequence[str], root: Path, limit: int | None) -> list[LoadedDataset]:
    datasets = []
    for name in names:
        dataset = load_dataset(name, root)
        if limit is not None:
            dataset = replace(dataset, puzzles=dataset.puzzles[:limit])
        datasets.append(dataset)
    return datasets


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout deve ser maior que zero.")
    if args.repeat < 1:
        parser.error("--repeat deve ser pelo menos 1.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit deve ser pelo menos 1.")
    try:
        algorithms = select_algorithms(args.algorithms)
        datasets = _load(args.datasets, args.data_dir, args.limit)
    except (OSError, ValueError) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 2
    for dataset in datasets:
        for item in dataset.invalid:
            print(
                f"aviso: {dataset.name}: {item.source}:{item.line} ignorado: {item.reason}",
                file=sys.stderr,
            )

    started = datetime.now()
    name = args.name or f"benchmark-{started:%Y%m%d-%H%M%S}"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / f"{name}.csv"
    json_path = args.output_dir / f"{name}.json"
    total = sum(len(d.puzzles) for d in datasets) * len(algorithms) * args.repeat

    rows = []
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        stream = run_benchmark(
            datasets, algorithms, timeout=args.timeout, repeat=args.repeat, seed=args.seed
        )
        for row in write_rows(stream, file):
            rows.append(row)
            if not args.quiet:
                print(
                    f"[{len(rows)}/{total}] {row['dataset']} {row['puzzle_id']} "
                    f"{row['algorithm']}: {row['status']}",
                    file=sys.stderr,
                )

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
    print(f"\nresultados em {csv_path}\nregistro da rodada em {json_path}")
    return 0
