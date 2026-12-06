import time

import pytest

from sudoku.benchmark.worker import Outcome
from sudoku.datasets import DEFAULT_ROOT

pytest.importorskip("httpx")
TestClient = pytest.importorskip("fastapi.testclient").TestClient
web_app = pytest.importorskip("sudoku.web.app")
Paths = web_app.Paths
REPO_ROOT = web_app.REPO_ROOT
create_app = web_app.create_app

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
TOP95_001 = "4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......"
CONFLICT = "55" + "0" * 79


class InlineWorker:
    delay = 0.0
    time_out = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def run(self, runner, grid, seed, timeout):
        if self.delay:
            time.sleep(self.delay)
        if self.time_out:
            return Outcome(timed_out=True)
        try:
            return Outcome(result=runner(grid, seed))
        except Exception as error:
            return Outcome(error=f"{type(error).__name__}: {error}")

    def close(self):
        return None


class SlowWorker(InlineWorker):
    delay = 0.05


class TimeoutWorker(InlineWorker):
    time_out = True


def fake_figures(csv_path, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "01_tempo_execucao.png"
    path.write_bytes(b"\x89PNG\r\n")
    return [path]


@pytest.fixture
def paths(tmp_path):
    return Paths(
        data_dir=DEFAULT_ROOT,
        results_dir=tmp_path / "results",
        figures_dir=tmp_path / "figures",
        official_dir=REPO_ROOT / "docs" / "resultados",
        analyze_script=REPO_ROOT / "experiments" / "analyze_benchmark.py",
        repo_dir=tmp_path,
    )


def make_client(paths, worker=InlineWorker):
    app = create_app(paths, worker_factory=worker, make_figures=fake_figures)
    return TestClient(app)


@pytest.fixture
def client(paths):
    with make_client(paths) as client:
        yield client


def wait_job(client, job_id, limit=20.0):
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] != "running":
            return job
        time.sleep(0.02)
    raise AssertionError("a rodada não terminou a tempo")


def test_health_and_static_page(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["busy"] is False
    page = client.get("/")
    assert page.status_code == 200
    assert "Sudoku como CSP" in page.text


def test_catalog_lists_algorithms_and_datasets(client):
    data = client.get("/api/catalog").json()
    names = [item["name"] for item in data["algorithms"]]
    assert names[0] == "backtracking"
    assert "min-conflicts" in names and "ortools" in names
    ortools = next(item for item in data["algorithms"] if item["name"] == "ortools")
    assert ortools["reference"] is True
    fc_mrv = next(item for item in data["algorithms"] if item["name"] == "forward-checking-mrv")
    assert (fc_mrv["inference"], fc_mrv["mrv"], fc_mrv["lcv"]) == ("forward-checking", True, False)
    top95 = next(item for item in data["datasets"] if item["name"] == "top95")
    assert top95["puzzles"] == 95


def test_dataset_puzzles(client):
    data = client.get("/api/datasets/top95").json()
    first = data["puzzles"][0]
    assert first["id"] == "top95-001"
    assert first["grid"] == TOP95_001.replace(".", "0")
    assert first["clues"] == 17
    assert client.get("/api/datasets/inexistente").status_code == 400


def test_solve_returns_metrics_and_validation(client):
    data = client.post(
        "/api/solve", json={"grid": CLASSIC, "algorithm": "ac3-mrv", "timeout": 5}
    ).json()
    assert data["status"] == "solved"
    assert data["solution"] == SOLUTION
    assert data["validation"] == {"constraints": True, "clues_preserved": True, "units_ok": 27}
    assert data["metrics"]["nodes"] >= 1
    assert data["clues"] == 30


def test_solve_min_conflicts_uses_seed_and_limits(client):
    data = client.post(
        "/api/solve",
        json={
            "grid": CLASSIC,
            "algorithm": "min-conflicts",
            "timeout": 5,
            "seed": 7,
            "max_iterations": 5000,
            "max_restarts": 2,
        },
    ).json()
    assert data["seed"] == 7
    assert "iterations" in data["metrics"]


@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({"grid": "123", "algorithm": "ac3"}, 422),
        ({"grid": CONFLICT, "algorithm": "ac3"}, 422),
        ({"grid": CLASSIC, "algorithm": "backtracking-mrv"}, 400),
        ({"grid": CLASSIC, "algorithm": "ac3", "timeout": 0}, 400),
        ({"grid": CLASSIC, "algorithm": "ac3", "timeout": 1000}, 400),
    ],
)
def test_solve_rejects_invalid_requests(client, payload, status):
    response = client.post("/api/solve", json=payload)
    assert response.status_code == status
    assert response.json()["detail"]


def test_solve_reports_timeout(paths):
    with make_client(paths, TimeoutWorker) as client:
        data = client.post(
            "/api/solve", json={"grid": CLASSIC, "algorithm": "backtracking", "timeout": 1}
        ).json()
    assert data["status"] == "timeout"
    assert data["solution"] is None


def test_solve_is_refused_while_another_measurement_runs(client):
    client.app.state.lab.lock.acquire("um benchmark")
    try:
        response = client.post("/api/solve", json={"grid": CLASSIC, "algorithm": "ac3"})
    finally:
        client.app.state.lab.lock.release()
    assert response.status_code == 409
    assert "benchmark" in response.json()["detail"]


def test_replay_returns_events_with_the_same_metrics(client):
    solved = client.post(
        "/api/solve", json={"grid": TOP95_001, "algorithm": "forward-checking-mrv"}
    ).json()
    data = client.post(
        "/api/replay",
        json={"grid": TOP95_001, "algorithm": "forward-checking-mrv", "max_events": 100},
    ).json()
    assert data["status"] == "solved"
    assert data["mode"] == "domains"
    assert len(data["events"]) == 100
    assert data["truncated"] is True
    assert data["total_events"] > 100
    assert len(data["initial"]) == 81
    assert data["metrics"]["nodes"] == solved["metrics"]["nodes"]
    assert data["config"] == {
        "inference": "forward-checking",
        "mrv": True,
        "lcv": False,
        "uses_domains": True,
    }


def test_replay_only_for_csp_configurations(client):
    for name in ("min-conflicts", "ortools"):
        response = client.post("/api/replay", json={"grid": CLASSIC, "algorithm": name})
        assert response.status_code == 400
    response = client.post(
        "/api/replay", json={"grid": CLASSIC, "algorithm": "ac3", "max_events": 99999}
    )
    assert response.status_code == 400


def test_compare_runs_every_algorithm_on_the_same_puzzle(client):
    job = client.post(
        "/api/jobs/compare",
        json={
            "grid": CLASSIC,
            "algorithms": ["backtracking", "ac3-mrv", "min-conflicts"],
            "timeout": 5,
            "repeat": 2,
        },
    ).json()
    assert job["kind"] == "compare"
    assert job["total"] == 6
    final = wait_job(client, job["id"])
    assert final["status"] == "done"
    assert final["done"] == 6
    table = {row["algorithm"]: row for row in final["comparison"]}
    assert table["ac3-mrv"]["status"] == "solved"
    assert table["ac3-mrv"]["runs"] == 2
    assert table["backtracking"]["nodes"] > table["ac3-mrv"]["nodes"]
    assert client.get("/api/health").json()["busy"] is False


def test_compare_rejects_empty_selection(client):
    response = client.post("/api/jobs/compare", json={"grid": CLASSIC, "algorithms": []})
    assert response.status_code == 400


def test_benchmark_writes_csv_json_and_figures(client, paths):
    job = client.post(
        "/api/jobs/benchmark",
        json={
            "datasets": ["easy50", "top95"],
            "algorithms": ["ac3-mrv", "forward-checking-mrv"],
            "timeout": 5,
            "limit": 2,
            "name": "rodada-teste",
        },
    ).json()
    assert job["total"] == 8
    final = wait_job(client, job["id"])
    assert final["status"] == "done"
    assert final["counts"]["solved"] == 8
    assert final["figures"] == ["01_tempo_execucao.png"]
    assert (paths.results_dir / "rodada-teste.csv").is_file()
    assert (paths.results_dir / "rodada-teste.json").is_file()

    runs = client.get("/api/results").json()["runs"]
    assert [run["id"] for run in runs] == ["oficial", "rodada-teste"]
    data = client.get("/api/results/rodada-teste").json()
    assert data["executions"] == 8
    assert data["puzzles"] == 4
    assert [row["algorithm"] for row in data["table"]] == ["forward-checking-mrv", "ac3-mrv"]
    assert data["figures"] == ["01_tempo_execucao.png"]
    figure = client.get("/api/results/rodada-teste/figures/01_tempo_execucao.png")
    assert figure.status_code == 200
    assert client.get("/api/results/rodada-teste/files/csv").status_code == 200


def test_benchmark_name_must_be_new_and_safe(client, paths):
    paths.results_dir.mkdir(parents=True)
    (paths.results_dir / "existente.csv").write_text("x", encoding="utf-8")
    base = {"datasets": ["easy50"], "algorithms": ["ac3"], "limit": 1}
    assert client.post("/api/jobs/benchmark", json={**base, "name": "existente"}).status_code == 409
    assert client.post("/api/jobs/benchmark", json={**base, "name": "../fora"}).status_code == 400
    assert client.post("/api/jobs/benchmark", json={**base, "datasets": []}).status_code == 400


def test_benchmark_cancel_keeps_partial_results(paths):
    with make_client(paths, SlowWorker) as client:
        job = client.post(
            "/api/jobs/benchmark",
            json={
                "datasets": ["easy50"],
                "algorithms": ["ac3-mrv"],
                "limit": 40,
                "name": "parcial",
            },
        ).json()
        busy = client.post("/api/solve", json={"grid": CLASSIC, "algorithm": "ac3"})
        assert busy.status_code == 409
        time.sleep(0.2)
        client.post(f"/api/jobs/{job['id']}/cancel")
        final = wait_job(client, job["id"])
    assert final["status"] == "cancelled"
    assert 0 < final["done"] < 40
    lines = (paths.results_dir / "parcial.csv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == final["done"] + 1
    assert (paths.results_dir / "parcial.json").is_file()


def test_official_results_summary_and_search(client):
    data = client.get("/api/results/oficial").json()
    assert data["run"]["official"] is True
    assert data["algorithms"] == 11
    assert data["executions"] == 1991
    names = [row["algorithm"] for row in data["table"]]
    assert names[0] == "backtracking" and names[-1] == "ortools"
    assert len(data["figures"]) == 5
    hard = client.get("/api/results/oficial", params={"difficulty": "hard"}).json()
    assert all(row["total"] < 200 for row in hard["table"])
    rows = client.get("/api/results/oficial/rows", params={"q": "top95-001", "limit": 5}).json()
    assert rows["total"] == 11
    assert len(rows["rows"]) == 5
    assert all(row["puzzle_id"] == "top95-001" for row in rows["rows"])


def test_unknown_results_and_files_return_404(client):
    assert client.get("/api/results/nada").status_code == 404
    assert client.get("/api/results/oficial/files/xml").status_code == 404
    assert client.get("/api/results/oficial/figures/../../README.md").status_code == 404
    assert client.get("/api/jobs/nada").status_code == 404


def test_static_files_are_not_cached(client):
    response = client.get("/styles.css")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_rows_can_be_filtered_by_exact_algorithm(client):
    rows = client.get("/api/results/oficial/rows", params={"algorithm": "ac3", "limit": 500}).json()
    assert rows["total"] > 0
    assert {row["algorithm"] for row in rows["rows"]} == {"ac3"}


def test_command_line_defaults_to_localhost():
    from sudoku.web.__main__ import HOST, build_parser

    args = build_parser().parse_args([])
    assert HOST == "127.0.0.1"
    assert args.port == 8000
    assert args.no_browser is False
