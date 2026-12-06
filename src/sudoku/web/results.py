from __future__ import annotations

import csv
import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from types import ModuleType

from sudoku.benchmark.runner import COLUMNS, ERROR, SOLVED, TIMEOUT, UNSOLVED

OFFICIAL_ID = "oficial"
ALGORITHM_ORDER = (
    "backtracking",
    "forward-checking",
    "forward-checking-lcv",
    "forward-checking-mrv",
    "forward-checking-mrv-lcv",
    "ac3",
    "ac3-lcv",
    "ac3-mrv",
    "ac3-mrv-lcv",
    "min-conflicts",
    "ortools",
)
DIFFICULTY_ORDER = ("easy", "medium", "hard", "very-hard")


@dataclass(frozen=True)
class SavedRun:
    id: str
    name: str
    csv_path: Path
    json_path: Path | None
    figures_dir: Path
    official: bool

    def figures(self) -> list[str]:
        if not self.figures_dir.is_dir():
            return []
        return sorted(path.name for path in self.figures_dir.glob("*.png"))

    def metadata(self) -> dict[str, object]:
        if self.json_path is None or not self.json_path.is_file():
            return {}
        try:
            return json.loads(self.json_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def rows(self) -> list[dict[str, str]]:
        with self.csv_path.open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None or not set(COLUMNS).issubset(reader.fieldnames):
                raise ValueError(f"{self.csv_path.name} não tem as colunas do benchmark.")
            return list(reader)


class ResultsStore:
    def __init__(self, results_dir: Path, figures_dir: Path, official_dir: Path) -> None:
        self.results_dir = results_dir
        self.figures_dir = figures_dir
        self.official_dir = official_dir

    def runs(self) -> list[SavedRun]:
        found: list[SavedRun] = []
        official = sorted(self.official_dir.glob("*.csv")) if self.official_dir.is_dir() else []
        if official:
            path = official[0]
            found.append(
                SavedRun(
                    OFFICIAL_ID,
                    path.stem,
                    path,
                    path.with_suffix(".json"),
                    self.official_dir,
                    True,
                )
            )
        if self.results_dir.is_dir():
            local = sorted(
                self.results_dir.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True
            )
            for path in local:
                if path.stem == OFFICIAL_ID:
                    continue
                found.append(
                    SavedRun(
                        path.stem,
                        path.stem,
                        path,
                        path.with_suffix(".json"),
                        self.figures_dir / path.stem,
                        False,
                    )
                )
        return found

    def get(self, run_id: str) -> SavedRun:
        for run in self.runs():
            if run.id == run_id:
                return run
        raise KeyError(run_id)


def describe(run: SavedRun) -> dict[str, object]:
    metadata = run.metadata()
    parameters = metadata.get("parameters", {}) if isinstance(metadata, dict) else {}
    return {
        "id": run.id,
        "name": run.name,
        "official": run.official,
        "rows": metadata.get("rows"),
        "started_at": metadata.get("started_at"),
        "timeout": parameters.get("timeout") if isinstance(parameters, dict) else None,
        "has_json": run.json_path is not None and run.json_path.is_file(),
    }


def _number(value: str) -> float | None:
    text = value.strip()
    return float(text) if text else None


def _median(values: list[float]) -> float | None:
    return float(median(values)) if values else None


def _ordered(names: set[str], order: tuple[str, ...]) -> list[str]:
    return [name for name in order if name in names] + sorted(names - set(order))


def summary(
    run: SavedRun, dataset: str | None = None, difficulty: str | None = None
) -> dict[str, object]:
    rows = run.rows()
    datasets = _ordered({row["dataset"] for row in rows}, ())
    difficulties = _ordered({row["difficulty"] for row in rows}, DIFFICULTY_ORDER)
    puzzles = {(row["dataset"], row["puzzle_id"]) for row in rows}
    algorithms = _ordered({row["algorithm"] for row in rows}, ALGORITHM_ORDER)
    selected = [
        row
        for row in rows
        if (not dataset or row["dataset"] == dataset)
        and (not difficulty or row["difficulty"] == difficulty)
    ]
    table = []
    for name in algorithms:
        group = [row for row in selected if row["algorithm"] == name]
        if not group:
            continue
        solved = [row for row in group if row["status"] == SOLVED]
        elapsed = [v for v in (_number(row["elapsed"]) for row in solved) if v is not None]
        nodes = [v for v in (_number(row["nodes"]) for row in solved) if v is not None]
        backtracks = [v for v in (_number(row["backtracks"]) for row in solved) if v is not None]
        table.append(
            {
                "algorithm": name,
                "total": len(group),
                "solved": len(solved),
                "timeouts": sum(1 for row in group if row["status"] == TIMEOUT),
                "unsolved": sum(1 for row in group if row["status"] == UNSOLVED),
                "errors": sum(1 for row in group if row["status"] == ERROR),
                "success_rate": 100.0 * len(solved) / len(group),
                "elapsed_median": _median(elapsed),
                "nodes_median": _median(nodes),
                "backtracks_median": _median(backtracks),
            }
        )
    metadata = run.metadata()
    timeouts = {row["timeout_limit"] for row in rows}
    return {
        "run": describe(run),
        "datasets": datasets,
        "difficulties": difficulties,
        "puzzles": len(puzzles),
        "algorithms": len(algorithms),
        "executions": len(rows),
        "timeout": float(next(iter(timeouts))) if len(timeouts) == 1 else None,
        "filters": {"dataset": dataset, "difficulty": difficulty},
        "table": table,
        "figures": run.figures(),
        "metadata": metadata,
    }


def search_rows(
    run: SavedRun,
    query: str = "",
    offset: int = 0,
    limit: int = 50,
    algorithm: str | None = None,
) -> dict[str, object]:
    rows = run.rows()
    if algorithm:
        rows = [row for row in rows if row["algorithm"] == algorithm]
    terms = [term.lower() for term in query.split() if term]
    if terms:
        rows = [
            row
            for row in rows
            if all(any(term in str(value).lower() for value in row.values()) for term in terms)
        ]
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    return {
        "columns": list(COLUMNS),
        "total": len(rows),
        "offset": offset,
        "rows": rows[offset : offset + limit],
    }


def load_analyzer(script: Path) -> ModuleType:
    name = "sudoku_web_analyze_benchmark"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, script)
    if spec is None or spec.loader is None:
        raise ImportError(f"não foi possível carregar {script}.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[name]
        raise
    return module


def figure_maker(script: Path):
    def make(csv_path: Path, output_dir: Path) -> list[Path]:
        analyzer = load_analyzer(script)
        rows = analyzer.load_rows([csv_path])
        return analyzer.generate_all(rows, output_dir)

    return make
