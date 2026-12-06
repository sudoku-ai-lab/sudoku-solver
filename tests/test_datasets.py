import csv
import json

import pytest

from sudoku.datasets import (
    CATALOG,
    DEFAULT_ROOT,
    InvalidPuzzleError,
    Puzzle,
    check_puzzle,
    count_clues,
    kaggle_difficulty,
    kaggle_level_ranges,
    load_dataset,
    load_file,
    main,
    read_blocks,
    read_csv,
    read_lines,
    sample_kaggle,
    write_sample,
)
from sudoku.validation import is_valid_solution

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
CONFLICT = "55" + "0" * 79


def blank(solution: str, clues: int) -> str:
    order = sorted(range(81), key=lambda i: (i * 37) % 81)
    keep = set(order[:clues])
    return "".join(ch if i in keep else "0" for i, ch in enumerate(solution))


def write_kaggle(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("puzzle", "solution"))
        writer.writerows(rows)
    return path


@pytest.fixture
def kaggle_csv(tmp_path):
    rows = [(blank(SOLUTION, clues), SOLUTION) for clues in range(30, 50) for _ in range(2)]
    rows += [(blank(SOLUTION, 25), SOLUTION), (blank(SOLUTION, 27), SOLUTION)]
    rows.append(("x" * 81, SOLUTION))
    rows.append((blank(SOLUTION, 26), SOLUTION[::-1]))
    return write_kaggle(tmp_path / "sudoku.csv", rows)


def test_count_clues_accepts_both_empty_markers():
    assert count_clues(PUZZLE) == 30
    assert count_clues(PUZZLE.replace("0", ".")) == 30


@pytest.mark.parametrize(
    ("clues", "level"),
    [(81, "easy"), (36, "easy"), (35, "medium"), (30, "medium"), (29, "hard"), (17, "hard")],
)
def test_kaggle_difficulty_uses_clue_ranges(clues, level):
    assert kaggle_difficulty(clues) == level


def test_kaggle_level_ranges_describe_every_level():
    assert kaggle_level_ranges() == {
        "easy": "36 pistas ou mais",
        "medium": "de 30 a 35 pistas",
        "hard": "29 pistas ou menos",
    }


def test_check_puzzle_normalizes_empty_cells():
    assert check_puzzle(PUZZLE.replace("0", "."), SOLUTION) == PUZZLE


@pytest.mark.parametrize(
    ("grid", "solution"),
    [(PUZZLE[:80], None), ("x" + PUZZLE[1:], None), (CONFLICT, None), (PUZZLE, SOLUTION[::-1])],
)
def test_check_puzzle_rejects_invalid_input(grid, solution):
    with pytest.raises(InvalidPuzzleError):
        check_puzzle(grid, solution)


def test_read_lines_skips_blank_lines_and_keeps_line_numbers(tmp_path):
    path = tmp_path / "puzzles.txt"
    path.write_text(f"{PUZZLE}\n\n{SOLUTION}\n", encoding="utf-8")
    assert [(line, grid) for line, grid, _, _ in read_lines(path)] == [(1, PUZZLE), (3, SOLUTION)]


def test_read_blocks_joins_nine_lines_per_puzzle(tmp_path):
    rows = [PUZZLE[i : i + 9] for i in range(0, 81, 9)]
    path = tmp_path / "blocks.txt"
    path.write_text("\n".join([*rows, "========", *rows]), encoding="utf-8")
    records = list(read_blocks(path))
    assert [(line, grid) for line, grid, _, _ in records] == [(1, PUZZLE), (11, PUZZLE)]


def test_read_csv_requires_puzzle_column(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("grid,solution\n", encoding="utf-8")
    with pytest.raises(ValueError, match="puzzle"):
        list(read_csv(path))


def test_load_file_reports_invalid_lines_and_keeps_the_valid_ones(tmp_path):
    path = tmp_path / "mixed.txt"
    path.write_text("\n".join([PUZZLE, CONFLICT, PUZZLE[:10], SOLUTION]), encoding="utf-8")
    dataset = load_file(path, name="mixed", reader=read_lines, difficulty="easy")
    assert [p.puzzle_id for p in dataset.puzzles] == ["mixed-001", "mixed-004"]
    assert [item.line for item in dataset.invalid] == [2, 3]
    assert all(item.source == "mixed.txt" and item.reason for item in dataset.invalid)
    assert {p.difficulty for p in dataset.puzzles} == {"easy"}


def test_load_file_reports_wrong_solution(tmp_path):
    path = write_kaggle(tmp_path / "k.csv", [(PUZZLE, SOLUTION), (PUZZLE, SOLUTION[::-1])])
    dataset = load_file(path, name="k", reader=read_csv)
    assert len(dataset.puzzles) == 1
    assert dataset.puzzles[0].solution == SOLUTION
    assert dataset.puzzles[0].difficulty == "medium"
    assert [item.line for item in dataset.invalid] == [3]


def test_load_dataset_rejects_unknown_name():
    with pytest.raises(ValueError, match="desconhecido"):
        load_dataset("nope")


def test_load_dataset_reports_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_dataset("top95", tmp_path)


@pytest.mark.parametrize(
    ("name", "size", "level"),
    [("easy50", 50, "easy"), ("top95", 95, "hard"), ("hardest", 11, "very-hard")],
)
def test_norvig_files_load_without_invalid_puzzles(name, size, level):
    dataset = load_dataset(name)
    assert len(dataset.puzzles) == size
    assert dataset.invalid == ()
    assert {p.difficulty for p in dataset.puzzles} == {level}
    assert len({p.puzzle_id for p in dataset.puzzles}) == size


def test_kaggle_sample_is_versioned_and_valid():
    dataset = load_dataset("kaggle-sample")
    assert dataset.invalid == ()
    levels = [p.difficulty for p in dataset.puzzles]
    assert {level: levels.count(level) for level in set(levels)} == {
        "easy": 300,
        "medium": 300,
        "hard": 300,
    }
    for puzzle in dataset.puzzles:
        assert kaggle_difficulty(puzzle.clues) == puzzle.difficulty
        assert is_valid_solution(puzzle.grid, puzzle.solution)
    manifest = json.loads((DEFAULT_ROOT / "samples" / "kaggle-sample.json").read_text("utf-8"))
    assert manifest["seed"] == 0
    assert manifest["per_level"] == 300


def test_catalog_points_to_existing_files():
    for spec in CATALOG.values():
        assert (DEFAULT_ROOT / spec.path).is_file()


def test_sample_is_reproducible_with_the_same_seed(kaggle_csv):
    first = sample_kaggle(kaggle_csv, 5, seed=1)
    second = sample_kaggle(kaggle_csv, 5, seed=1)
    other = sample_kaggle(kaggle_csv, 5, seed=2)
    ids = [p.puzzle_id for _, p in first.puzzles]
    assert ids == [p.puzzle_id for _, p in second.puzzles]
    assert ids != [p.puzzle_id for _, p in other.puzzles]


def test_sample_respects_levels_and_reports_invalid_rows(kaggle_csv):
    sample = sample_kaggle(kaggle_csv, 5, seed=0)
    levels = [p.difficulty for _, p in sample.puzzles]
    assert levels == ["easy"] * 5 + ["medium"] * 5 + ["hard"] * 2
    assert sample.rows == 44
    assert sample.available == {"easy": 28, "medium": 12, "hard": 3}
    assert [item.line for item in sample.invalid] == [44, 45]
    for row, puzzle in sample.puzzles:
        assert puzzle.puzzle_id == f"kaggle-{row:07d}"
        assert kaggle_difficulty(puzzle.clues) == puzzle.difficulty


def test_sample_rejects_non_positive_size(kaggle_csv):
    with pytest.raises(ValueError):
        sample_kaggle(kaggle_csv, 0, seed=0)


def test_written_sample_loads_back(kaggle_csv, tmp_path):
    sample = sample_kaggle(kaggle_csv, 5, seed=0)
    output = tmp_path / "samples" / "sample.csv"
    manifest = write_sample(sample, output, source=kaggle_csv, per_level=5, seed=0)
    dataset = load_file(output, name="kaggle-sample", reader=read_csv)
    assert dataset.invalid == ()
    assert [p for p in dataset.puzzles] == [
        Puzzle("kaggle-sample", p.puzzle_id, p.grid, p.difficulty, p.solution)
        for _, p in sample.puzzles
    ]
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["source_rows"] == 44
    assert data["sampled_per_level"] == {"easy": 5, "medium": 5, "hard": 2}
    assert len(data["invalid"]) == 2


def test_cli_sample_and_check(kaggle_csv, tmp_path, capsys):
    root = tmp_path / "datasets"
    output = root / "samples" / "kaggle-sample.csv"
    args = ["--data-dir", str(root), "sample", "--source", str(kaggle_csv), "--per-level", "3"]
    assert main(args) == 0
    assert output.is_file()
    assert main(["--data-dir", str(root), "check", "kaggle-sample"]) == 0
    assert "kaggle-sample: 8 válidos" in capsys.readouterr().out


def test_cli_check_fails_for_missing_files(tmp_path, capsys):
    assert main(["--data-dir", str(tmp_path), "check", "top95"]) == 1
    assert "top95" in capsys.readouterr().err
