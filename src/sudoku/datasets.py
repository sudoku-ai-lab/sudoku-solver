from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from sudoku.board import CELLS, DIGIT_CHARS, EMPTY_CHARS, Board
from sudoku.validation import is_valid_solution

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "datasets"
BLOCK_SEPARATOR = "========"
SAMPLE_COLUMNS = ("id", "source_row", "puzzle", "solution", "clues", "difficulty")
KAGGLE_LEVELS = (("easy", 36), ("medium", 30), ("hard", 0))

RawRecord = tuple[int, str, str | None, dict[str, str]]
Reader = Callable[[Path], Iterator[RawRecord]]


class InvalidPuzzleError(ValueError):
    pass


@dataclass(frozen=True)
class Puzzle:
    dataset: str
    puzzle_id: str
    grid: str
    difficulty: str
    solution: str | None = None

    @property
    def clues(self) -> int:
        return count_clues(self.grid)


@dataclass(frozen=True)
class InvalidPuzzle:
    source: str
    line: int
    reason: str


@dataclass(frozen=True)
class LoadedDataset:
    name: str
    puzzles: tuple[Puzzle, ...]
    invalid: tuple[InvalidPuzzle, ...]


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    path: str
    reader: Reader
    difficulty: str | None
    origin: str


def count_clues(grid: str) -> int:
    return sum(1 for ch in grid if ch not in EMPTY_CHARS)


def kaggle_difficulty(clues: int) -> str:
    for level, minimum in KAGGLE_LEVELS:
        if clues >= minimum:
            return level
    raise ValueError(f"número de pistas inválido: {clues}.")


def kaggle_level_ranges() -> dict[str, str]:
    ranges: dict[str, str] = {}
    upper: int | None = None
    for level, minimum in KAGGLE_LEVELS:
        if upper is None:
            ranges[level] = f"{minimum} pistas ou mais"
        elif minimum == 0:
            ranges[level] = f"{upper} pistas ou menos"
        else:
            ranges[level] = f"de {minimum} a {upper} pistas"
        upper = minimum - 1
    return ranges


def check_puzzle(grid: str, solution: str | None = None) -> str:
    try:
        normalized = Board.from_string(grid).to_string()
    except ValueError as error:
        raise InvalidPuzzleError(str(error)) from error
    if solution is not None and not is_valid_solution(normalized, solution):
        raise InvalidPuzzleError("a solução informada não resolve o puzzle.")
    return normalized


def read_lines(path: Path) -> Iterator[RawRecord]:
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            text = line.strip()
            if text:
                yield number, text, None, {}


def read_blocks(path: Path) -> Iterator[RawRecord]:
    rows: list[str] = []
    start = 0
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            text = line.strip()
            if text == BLOCK_SEPARATOR:
                if rows:
                    yield start, "".join(rows), None, {}
                rows = []
            elif text:
                if not rows:
                    start = number
                rows.append(text)
    if rows:
        yield start, "".join(rows), None, {}


def read_csv(path: Path) -> Iterator[RawRecord]:
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None or "puzzle" not in reader.fieldnames:
            raise ValueError(f"{path.name} não tem a coluna 'puzzle'.")
        for row in reader:
            yield reader.line_num, row["puzzle"], row.get("solution") or None, row


CATALOG: dict[str, DatasetSpec] = {
    spec.name: spec
    for spec in (
        DatasetSpec(
            "easy50", "norvig/easy50.txt", read_blocks, "easy", "https://norvig.com/easy50.txt"
        ),
        DatasetSpec(
            "top95", "norvig/top95.txt", read_lines, "hard", "https://norvig.com/top95.txt"
        ),
        DatasetSpec(
            "hardest",
            "norvig/hardest.txt",
            read_lines,
            "very-hard",
            "https://norvig.com/hardest.txt",
        ),
        DatasetSpec(
            "kaggle-sample",
            "samples/kaggle-sample.csv",
            read_csv,
            None,
            "https://www.kaggle.com/datasets/rohanrao/sudoku",
        ),
    )
}


def load_file(
    path: Path,
    *,
    name: str,
    reader: Reader,
    difficulty: str | None = None,
) -> LoadedDataset:
    puzzles: list[Puzzle] = []
    invalid: list[InvalidPuzzle] = []
    for position, (line, grid, solution, extra) in enumerate(reader(path), start=1):
        try:
            normalized = check_puzzle(grid, solution)
        except InvalidPuzzleError as error:
            invalid.append(InvalidPuzzle(path.name, line, str(error)))
            continue
        puzzle_id = extra.get("id") or f"{name}-{position:03d}"
        level = extra.get("difficulty") or difficulty or kaggle_difficulty(count_clues(normalized))
        puzzles.append(Puzzle(name, puzzle_id, normalized, level, solution))
    return LoadedDataset(name, tuple(puzzles), tuple(invalid))


def load_dataset(name: str, root: Path = DEFAULT_ROOT) -> LoadedDataset:
    if name not in CATALOG:
        options = ", ".join(CATALOG)
        raise ValueError(f"conjunto desconhecido {name!r}; use um de: {options}.")
    spec = CATALOG[name]
    path = root / spec.path
    if not path.is_file():
        raise FileNotFoundError(f"arquivo do conjunto {name!r} não encontrado: {path}.")
    return load_file(path, name=name, reader=spec.reader, difficulty=spec.difficulty)


@dataclass(frozen=True)
class KaggleSample:
    puzzles: tuple[tuple[int, Puzzle], ...]
    invalid: tuple[InvalidPuzzle, ...]
    rows: int
    available: dict[str, int]


def _quick_clues(grid: str) -> int | None:
    if len(grid) != CELLS or any(ch not in DIGIT_CHARS and ch not in EMPTY_CHARS for ch in grid):
        return None
    return count_clues(grid)


def sample_kaggle(source: Path, per_level: int, seed: int) -> KaggleSample:
    if per_level < 1:
        raise ValueError("per_level deve ser >= 1.")
    rng = random.Random(seed)
    levels = [level for level, _ in KAGGLE_LEVELS]
    reservoirs: dict[str, list[tuple[int, Puzzle]]] = {level: [] for level in levels}
    seen = dict.fromkeys(levels, 0)
    invalid: list[InvalidPuzzle] = []
    rows = 0
    for line, grid, solution, _ in read_csv(source):
        rows += 1
        clues = _quick_clues(grid)
        if clues is None:
            invalid.append(InvalidPuzzle(source.name, line, "grade com formato inválido."))
            continue
        level = kaggle_difficulty(clues)
        position = seen[level]
        seen[level] += 1
        reservoir = reservoirs[level]
        slot = position if position < per_level else rng.randrange(position + 1)
        if slot >= per_level:
            continue
        try:
            normalized = check_puzzle(grid, solution)
        except InvalidPuzzleError as error:
            invalid.append(InvalidPuzzle(source.name, line, str(error)))
            continue
        row = line - 1
        entry = (row, Puzzle("kaggle-sample", f"kaggle-{row:07d}", normalized, level, solution))
        if slot < len(reservoir):
            reservoir[slot] = entry
        else:
            reservoir.append(entry)
    puzzles = tuple(entry for level in levels for entry in sorted(reservoirs[level]))
    return KaggleSample(puzzles, tuple(invalid), rows, seen)


def write_sample(
    sample: KaggleSample, output: Path, *, source: Path, per_level: int, seed: int
) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(SAMPLE_COLUMNS)
        for row, puzzle in sample.puzzles:
            writer.writerow(
                (
                    puzzle.puzzle_id,
                    row,
                    puzzle.grid,
                    puzzle.solution,
                    puzzle.clues,
                    puzzle.difficulty,
                )
            )
    counts = {level: 0 for level, _ in KAGGLE_LEVELS}
    for _, puzzle in sample.puzzles:
        counts[puzzle.difficulty] += 1
    manifest = {
        "source": source.name,
        "source_bytes": source.stat().st_size,
        "source_rows": sample.rows,
        "seed": seed,
        "per_level": per_level,
        "levels": kaggle_level_ranges(),
        "available_per_level": sample.available,
        "sampled_per_level": counts,
        "invalid": [{"line": item.line, "reason": item.reason} for item in sample.invalid],
    }
    manifest_path = output.with_suffix(".json")
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def _check_command(root: Path, names: Sequence[str]) -> int:
    status = 0
    for name in names:
        try:
            dataset = load_dataset(name, root)
        except (OSError, ValueError) as error:
            print(f"{name}: erro: {error}", file=sys.stderr)
            status = 1
            continue
        levels: dict[str, int] = {}
        for puzzle in dataset.puzzles:
            levels[puzzle.difficulty] = levels.get(puzzle.difficulty, 0) + 1
        summary = ", ".join(f"{level}: {count}" for level, count in levels.items())
        print(
            f"{name}: {len(dataset.puzzles)} válidos ({summary}); {len(dataset.invalid)} inválidos"
        )
        for item in dataset.invalid:
            print(f"  {item.source}:{item.line}: {item.reason}")
    return status


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sudoku.datasets",
        description="Carrega, confere e amostra os conjuntos de puzzles.",
    )
    parser.add_argument(
        "--data-dir", type=Path, default=DEFAULT_ROOT, help="pasta datasets/ do projeto"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="carrega os conjuntos e lista os puzzles inválidos")
    check.add_argument(
        "names", nargs="*", help=f"conjuntos a conferir (padrão: todos: {', '.join(CATALOG)})"
    )
    sample = commands.add_parser("sample", help="sorteia a amostra do CSV do Kaggle")
    sample.add_argument(
        "--source", type=Path, help="CSV do Kaggle (padrão: <data-dir>/raw/sudoku.csv)"
    )
    sample.add_argument(
        "--per-level", type=int, default=300, help="puzzles por faixa (padrão: 300)"
    )
    sample.add_argument("--seed", type=int, default=0, help="semente do sorteio (padrão: 0)")
    sample.add_argument(
        "--output", type=Path, help="CSV da amostra (padrão: <data-dir>/samples/kaggle-sample.csv)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root: Path = args.data_dir
    if args.command == "check":
        return _check_command(root, args.names or list(CATALOG))
    source = args.source or root / "raw" / "sudoku.csv"
    output = args.output or root / CATALOG["kaggle-sample"].path
    if not source.is_file():
        print(f"erro: CSV do Kaggle não encontrado: {source}", file=sys.stderr)
        return 1
    sample = sample_kaggle(source, args.per_level, args.seed)
    manifest = write_sample(sample, output, source=source, per_level=args.per_level, seed=args.seed)
    print(f"{len(sample.puzzles)} puzzles de {sample.rows} linhas salvos em {output}")
    print(f"registro da amostra em {manifest}; {len(sample.invalid)} linhas inválidas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
