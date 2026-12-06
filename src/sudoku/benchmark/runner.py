from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import TextIO

from sudoku import __version__
from sudoku.benchmark.algorithms import Runner
from sudoku.benchmark.worker import Outcome, Worker
from sudoku.datasets import LoadedDataset, Puzzle
from sudoku.validation import is_valid_solution

COLUMNS = (
    "dataset",
    "puzzle_id",
    "difficulty",
    "clues",
    "algorithm",
    "repetition",
    "seed",
    "status",
    "elapsed",
    "nodes",
    "backtracks",
    "iterations",
    "initial_conflicts",
    "final_conflicts",
    "timeout_limit",
    "error",
)
SOLVED = "solved"
UNSOLVED = "unsolved"
TIMEOUT = "timeout"
ERROR = "error"

Row = dict[str, object]


def derive_seed(base_seed: int, puzzle_id: str, repetition: int) -> int:
    digest = hashlib.sha256(f"{base_seed}:{puzzle_id}:{repetition}".encode()).digest()
    return int.from_bytes(digest[:4], "big")


def build_row(
    puzzle: Puzzle,
    algorithm: str,
    repetition: int,
    seed: int,
    timeout: float,
    outcome: Outcome,
) -> Row:
    row: Row = dict.fromkeys(COLUMNS, "")
    row.update(
        dataset=puzzle.dataset,
        puzzle_id=puzzle.puzzle_id,
        difficulty=puzzle.difficulty,
        clues=puzzle.clues,
        algorithm=algorithm,
        repetition=repetition,
        seed=seed,
        timeout_limit=timeout,
    )
    if outcome.timed_out:
        row["status"] = TIMEOUT
        return row
    if outcome.result is None:
        row.update(status=ERROR, error=outcome.error or "")
        return row
    result = outcome.result
    for name, value in result.metrics().items():
        if name in row:
            row[name] = value
    if result.solution is None:
        row["status"] = UNSOLVED
    elif is_valid_solution(puzzle.grid, result.solution):
        row["status"] = SOLVED
    else:
        row.update(status=ERROR, error="a solução devolvida não resolve o puzzle.")
    return row


def run_benchmark(
    datasets: Sequence[LoadedDataset],
    algorithms: Mapping[str, Runner],
    *,
    timeout: float,
    repeat: int = 1,
    seed: int = 0,
    worker_factory: Callable[[], Worker] = Worker,
) -> Iterator[Row]:
    if timeout <= 0 or repeat < 1:
        raise ValueError("timeout deve ser > 0 e repeat deve ser >= 1.")
    with worker_factory() as worker:
        for dataset in datasets:
            for puzzle in dataset.puzzles:
                for repetition in range(1, repeat + 1):
                    run_seed = derive_seed(seed, puzzle.puzzle_id, repetition)
                    for name, runner in algorithms.items():
                        outcome = worker.run(runner, puzzle.grid, run_seed, timeout)
                        yield build_row(puzzle, name, repetition, run_seed, timeout, outcome)


def write_rows(rows: Iterator[Row], file: TextIO) -> Iterator[Row]:
    writer = csv.DictWriter(file, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
        file.flush()
        yield row


def git_state(cwd: Path) -> dict[str, object]:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}
    return {"commit": commit, "dirty": bool(status.strip())}


def _describe(runner: Runner) -> object:
    if is_dataclass(runner) and not isinstance(runner, type):
        return {"type": type(runner).__name__, **asdict(runner)}
    return getattr(runner, "__qualname__", repr(runner))


def build_metadata(
    datasets: Sequence[LoadedDataset],
    algorithms: Mapping[str, Runner],
    *,
    timeout: float,
    repeat: int,
    seed: int,
    started: datetime,
    finished: datetime,
    repo: Path,
    rows: int,
) -> dict[str, object]:
    return {
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "rows": rows,
        "sudoku_version": __version__,
        "git": git_state(repo),
        "python": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "parameters": {"timeout": timeout, "repeat": repeat, "seed": seed},
        "algorithms": {name: _describe(runner) for name, runner in algorithms.items()},
        "datasets": [
            {
                "name": dataset.name,
                "puzzles": len(dataset.puzzles),
                "invalid": len(dataset.invalid),
            }
            for dataset in datasets
        ],
    }


def write_metadata(metadata: Mapping[str, object], path: Path) -> None:
    path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def summarize(rows: Sequence[Row]) -> str:
    groups: dict[tuple[str, str, str], list[Row]] = {}
    for row in rows:
        key = (str(row["dataset"]), str(row["difficulty"]), str(row["algorithm"]))
        groups.setdefault(key, []).append(row)
    header = ("conjunto", "dificuldade", "algoritmo", "resolvidos", "tempo esgotado", "mediana (s)")
    lines = [header]
    for (dataset, difficulty, algorithm), group in groups.items():
        solved = [float(row["elapsed"]) for row in group if row["status"] == SOLVED]
        timeouts = sum(1 for row in group if row["status"] == TIMEOUT)
        middle = f"{median(solved):.4f}" if solved else "-"
        lines.append(
            (
                dataset,
                difficulty,
                algorithm,
                f"{len(solved)}/{len(group)}",
                str(timeouts),
                middle,
            )
        )
    widths = [max(len(line[i]) for line in lines) for i in range(len(header))]
    return "\n".join(
        "  ".join(cell.ljust(w) for cell, w in zip(line, widths, strict=True)) for line in lines
    )
