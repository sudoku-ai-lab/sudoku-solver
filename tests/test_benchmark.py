import csv
import io
import json
import time

import pytest

from sudoku.benchmark import (
    COLUMNS,
    ORTOOLS,
    CspRunner,
    MinConflictsRunner,
    OrToolsRunner,
    Outcome,
    Worker,
    build_row,
    default_algorithms,
    derive_seed,
    run_benchmark,
    select_algorithms,
)
from sudoku.benchmark.cli import main
from sudoku.benchmark.ortools_solver import has_ortools
from sudoku.benchmark.runner import summarize, write_rows
from sudoku.datasets import LoadedDataset, Puzzle
from sudoku.solvers import SOLVERS, SolveResult
from sudoku.validation import is_valid_solution

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
NO_SOLUTION = "12345678." + "........9" + "." * 63
OTHER = "003020600900305001001806400008102900700000008006708200002609500800203009005010300"


def sleepy(grid: str, seed: int) -> SolveResult:
    time.sleep(30)
    return SolveResult(None, 0, 0, 30.0)


def wrong(grid: str, seed: int) -> SolveResult:
    return SolveResult(SOLUTION[::-1], 1, 0, 0.001)


def broken(grid: str, seed: int) -> SolveResult:
    raise RuntimeError("falhou")


def echo_seed(grid: str, seed: int) -> SolveResult:
    return SolveResult(None, seed, 0, 0.0)


class InlineWorker:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def run(self, runner, grid, seed, timeout):
        name = runner.name if isinstance(runner, CspRunner) else runner.__name__
        self.calls.append((name, grid, seed))
        try:
            return Outcome(result=runner(grid, seed))
        except Exception as error:
            return Outcome(error=str(error))


def dataset(name: str, *grids: str) -> LoadedDataset:
    puzzles = tuple(
        Puzzle(name, f"{name}-{i:03d}", grid, "easy") for i, grid in enumerate(grids, start=1)
    )
    return LoadedDataset(name, puzzles, ())


def test_default_algorithms_cover_all_solvers_min_conflicts_and_optional_ortools():
    algorithms = default_algorithms()
    expected = {*SOLVERS, "min-conflicts"}
    if has_ortools():
        expected.add(ORTOOLS)
    assert set(algorithms) == expected
    assert algorithms["ac3"] == CspRunner("ac3")
    assert algorithms["min-conflicts"] == MinConflictsRunner()
    if has_ortools():
        assert algorithms[ORTOOLS] == OrToolsRunner()


def test_default_algorithms_exclude_ortools_when_unavailable(monkeypatch):
    monkeypatch.setattr("sudoku.benchmark.algorithms.has_ortools", lambda: False)
    algorithms = default_algorithms()
    assert set(algorithms) == {*SOLVERS, "min-conflicts"}
    with pytest.raises(ValueError, match="experiments"):
        select_algorithms([ORTOOLS])


def test_select_algorithms_keeps_requested_order():
    assert list(select_algorithms(["ac3", "backtracking"])) == ["ac3", "backtracking"]
    assert select_algorithms(["all"]) == default_algorithms()
    with pytest.raises(ValueError, match="desconhecido"):
        select_algorithms(["nope"])


def test_runners_pass_seed_only_to_min_conflicts():
    result = CspRunner("forward-checking-mrv")(PUZZLE, 123)
    assert result.solution == SOLUTION
    first = MinConflictsRunner(2_000, 2)(PUZZLE, 5)
    second = MinConflictsRunner(2_000, 2)(PUZZLE, 5)
    assert first.solution == second.solution
    assert first.nodes == second.nodes


def test_derive_seed_is_stable_and_varies():
    assert derive_seed(0, "top95-001", 1) == derive_seed(0, "top95-001", 1)
    seeds = {derive_seed(0, "top95-001", 1), derive_seed(0, "top95-001", 2)}
    seeds |= {derive_seed(1, "top95-001", 1), derive_seed(0, "top95-002", 1)}
    assert len(seeds) == 4


def test_every_algorithm_gets_the_same_puzzles_in_the_same_order():
    worker = InlineWorker()
    algorithms = {"a": CspRunner("ac3"), "b": CspRunner("forward-checking")}
    rows = list(
        run_benchmark(
            [dataset("one", PUZZLE, OTHER), dataset("two", PUZZLE)],
            algorithms,
            timeout=5,
            repeat=2,
            worker_factory=lambda: worker,
        )
    )
    assert len(rows) == 3 * 2 * 2
    by_algorithm = {
        name: [
            (r["dataset"], r["puzzle_id"], r["repetition"]) for r in rows if r["algorithm"] == name
        ]
        for name in algorithms
    }
    assert by_algorithm["a"] == by_algorithm["b"]
    assert [call[0] for call in worker.calls[:4]] == ["ac3", "forward-checking"] * 2
    assert all(row["status"] == "solved" for row in rows)


def test_seed_depends_on_puzzle_and_repetition_not_on_algorithm():
    rows = list(
        run_benchmark(
            [dataset("one", PUZZLE)],
            {"x": echo_seed, "y": echo_seed},
            timeout=5,
            repeat=2,
            seed=7,
            worker_factory=InlineWorker,
        )
    )
    assert rows[0]["seed"] == rows[1]["seed"] == rows[0]["nodes"]
    assert rows[0]["seed"] == derive_seed(7, "one-001", 1)
    assert rows[2]["seed"] == derive_seed(7, "one-001", 2)


def test_run_benchmark_rejects_invalid_parameters():
    with pytest.raises(ValueError):
        list(run_benchmark([], {}, timeout=0))
    with pytest.raises(ValueError):
        list(run_benchmark([], {}, timeout=1, repeat=0))


def puzzle() -> Puzzle:
    return Puzzle("one", "one-001", PUZZLE, "easy")


def test_build_row_marks_solved_unsolved_and_metrics():
    solved = build_row(
        puzzle(), "ac3", 1, 9, 10.0, Outcome(result=SolveResult(SOLUTION, 51, 0, 0.5))
    )
    assert solved["status"] == "solved"
    assert (solved["nodes"], solved["backtracks"], solved["elapsed"]) == (51, 0, 0.5)
    assert solved["iterations"] == ""
    assert solved["clues"] == 30
    assert list(solved) == list(COLUMNS)
    unsolved = build_row(puzzle(), "x", 1, 9, 10.0, Outcome(result=SolveResult(None, 3, 3, 0.1)))
    assert unsolved["status"] == "unsolved"


def test_build_row_keeps_min_conflicts_metrics():
    result = SolveResult(SOLUTION, 10, 1, 0.2, iterations=4, initial_conflicts=8, final_conflicts=0)
    row = build_row(puzzle(), "min-conflicts", 1, 9, 10.0, Outcome(result=result))
    assert (row["iterations"], row["initial_conflicts"], row["final_conflicts"]) == (4, 8, 0)


def test_build_row_flags_timeout_and_errors():
    timeout = build_row(puzzle(), "x", 1, 9, 10.0, Outcome(timed_out=True))
    assert timeout["status"] == "timeout"
    assert timeout["elapsed"] == timeout["nodes"] == ""
    assert timeout["timeout_limit"] == 10.0
    wrong_row = build_row(
        puzzle(), "x", 1, 9, 10.0, Outcome(result=SolveResult(SOLUTION[::-1], 1, 0, 0.1))
    )
    assert wrong_row["status"] == "error"
    assert "não resolve" in wrong_row["error"]
    error = build_row(puzzle(), "x", 1, 9, 10.0, Outcome(error="RuntimeError: falhou"))
    assert (error["status"], error["error"]) == ("error", "RuntimeError: falhou")


def test_write_rows_streams_csv_with_header():
    buffer = io.StringIO()
    rows = list(
        write_rows(
            run_benchmark(
                [dataset("one", PUZZLE)],
                {"ac3": CspRunner("ac3")},
                timeout=5,
                worker_factory=InlineWorker,
            ),
            buffer,
        )
    )
    parsed = list(csv.DictReader(io.StringIO(buffer.getvalue())))
    assert len(parsed) == len(rows) == 1
    assert tuple(parsed[0]) == COLUMNS
    assert parsed[0]["status"] == "solved"


def test_summarize_counts_solved_and_timeouts():
    rows = [
        build_row(puzzle(), "a", 1, 0, 1.0, Outcome(result=SolveResult(SOLUTION, 1, 0, 0.5))),
        build_row(puzzle(), "a", 2, 0, 1.0, Outcome(timed_out=True)),
    ]
    text = summarize(rows)
    assert "1/2" in text
    assert "0.5000" in text


def test_worker_runs_real_solvers_and_reports_unsolved():
    with Worker() as worker:
        solved = worker.run(CspRunner("ac3-mrv"), PUZZLE, 0, 30)
        unsolved = worker.run(CspRunner("ac3"), NO_SOLUTION, 0, 30)
    assert solved.result.solution == SOLUTION
    assert unsolved.result.solution is None
    assert worker.restarts == 0


@pytest.mark.slow
def test_worker_times_out_and_recovers():
    with Worker() as worker:
        started = time.perf_counter()
        late = worker.run(sleepy, PUZZLE, 0, 0.5)
        elapsed = time.perf_counter() - started
        after = worker.run(CspRunner("ac3"), PUZZLE, 0, 30)
        failed = worker.run(broken, PUZZLE, 0, 30)
        bad = worker.run(wrong, PUZZLE, 0, 30)
    assert late.timed_out
    assert elapsed < 10
    assert worker.restarts == 1
    assert after.result.solution == SOLUTION
    assert failed.error == "RuntimeError: falhou"
    assert bad.result.solution == SOLUTION[::-1]


def test_cli_runs_a_small_benchmark(tmp_path, capsys):
    args = [
        "--datasets",
        "hardest",
        "easy50",
        "--algorithms",
        "forward-checking-mrv",
        "ac3-mrv-lcv",
        "--limit",
        "1",
        "--timeout",
        "30",
        "--output-dir",
        str(tmp_path),
        "--name",
        "run",
        "--quiet",
    ]
    assert main(args) == 0
    rows = list(csv.DictReader((tmp_path / "run.csv").open(encoding="utf-8")))
    assert [(r["dataset"], r["algorithm"]) for r in rows] == [
        ("hardest", "forward-checking-mrv"),
        ("hardest", "ac3-mrv-lcv"),
        ("easy50", "forward-checking-mrv"),
        ("easy50", "ac3-mrv-lcv"),
    ]
    assert {r["status"] for r in rows} == {"solved"}
    metadata = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert metadata["rows"] == 4
    assert metadata["parameters"] == {"timeout": 30.0, "repeat": 1, "seed": 0}
    assert [d["name"] for d in metadata["datasets"]] == ["hardest", "easy50"]
    assert "resultados em" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [["--timeout", "0"], ["--repeat", "0"], ["--limit", "0"]],
)
def test_cli_rejects_invalid_numbers(args):
    with pytest.raises(SystemExit):
        main(args)


def test_cli_reports_unknown_names(tmp_path, capsys):
    assert main(["--datasets", "nope", "--output-dir", str(tmp_path)]) == 2
    assert main(["--algorithms", "nope", "--output-dir", str(tmp_path)]) == 2
    assert "erro" in capsys.readouterr().err


@pytest.mark.skipif(not has_ortools(), reason="pacote opcional ortools não está instalado")
def test_ortools_runner_and_cli_benchmark_integration(tmp_path):
    runner_result = OrToolsRunner()(PUZZLE, 7)
    assert runner_result.solution == SOLUTION
    assert is_valid_solution(PUZZLE, runner_result.solution)

    args = [
        "--datasets",
        "hardest",
        "--algorithms",
        "ac3-mrv-lcv",
        ORTOOLS,
        "--limit",
        "2",
        "--timeout",
        "30",
        "--output-dir",
        str(tmp_path),
        "--name",
        "ortools-run",
        "--quiet",
    ]
    assert main(args) == 0
    rows = list(csv.DictReader((tmp_path / "ortools-run.csv").open(encoding="utf-8")))
    assert len(rows) == 4
    assert all(tuple(row) == COLUMNS for row in rows)
    assert {row["algorithm"] for row in rows} == {"ac3-mrv-lcv", ORTOOLS}
    assert {row["status"] for row in rows} == {"solved"}

    metadata = json.loads((tmp_path / "ortools-run.json").read_text(encoding="utf-8"))
    assert metadata["algorithms"][ORTOOLS] == {"type": "OrToolsRunner", "num_workers": 1}
