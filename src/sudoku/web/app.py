from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from sudoku import __version__
from sudoku.benchmark.worker import Worker
from sudoku.board import InvalidBoardError
from sudoku.datasets import DEFAULT_ROOT
from sudoku.web.jobs import FigureMaker, RunManager, active_label
from sudoku.web.results import ResultsStore, describe, figure_maker, search_rows, summary
from sudoku.web.service import (
    BusyError,
    Lab,
    MeasurementLock,
    WorkerLike,
    catalog,
    dataset_puzzles,
)

REPO_ROOT = DEFAULT_ROOT.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"


@dataclass(frozen=True)
class Paths:
    data_dir: Path = DEFAULT_ROOT
    results_dir: Path = REPO_ROOT / "experiments" / "results"
    figures_dir: Path = REPO_ROOT / "experiments" / "figures"
    official_dir: Path = REPO_ROOT / "docs" / "resultados"
    analyze_script: Path = REPO_ROOT / "experiments" / "analyze_benchmark.py"
    repo_dir: Path = REPO_ROOT


class SolveRequest(BaseModel):
    grid: str
    algorithm: str
    timeout: float = 10.0
    seed: int = 0
    max_iterations: int | None = Field(default=None, ge=0)
    max_restarts: int | None = Field(default=None, ge=1)


class ReplayRequest(BaseModel):
    grid: str
    algorithm: str
    timeout: float = 10.0
    max_events: int = 500


class CompareRequest(BaseModel):
    grid: str
    algorithms: list[str]
    timeout: float = 2.0
    repeat: int = 1
    seed: int = 0
    label: str | None = None
    max_iterations: int | None = Field(default=None, ge=0)
    max_restarts: int | None = Field(default=None, ge=1)


class BenchmarkRequest(BaseModel):
    datasets: list[str]
    algorithms: list[str]
    timeout: float = 2.0
    repeat: int = 1
    seed: int = 0
    limit: int | None = None
    name: str | None = None


def create_app(
    paths: Paths | None = None,
    *,
    worker_factory: Callable[[], WorkerLike] = Worker,
    make_figures: FigureMaker | None = None,
) -> FastAPI:
    paths = paths or Paths()
    lock = MeasurementLock()
    lab = Lab(worker_factory, lock)
    manager = RunManager(
        lock,
        results_dir=paths.results_dir,
        figures_dir=paths.figures_dir,
        data_dir=paths.data_dir,
        repo_dir=paths.repo_dir,
        worker_factory=worker_factory,
        figure_maker=make_figures or figure_maker(paths.analyze_script),
    )
    store = ResultsStore(paths.results_dir, paths.figures_dir, paths.official_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        lab.close()

    app = FastAPI(title="Sudoku como CSP", version=__version__, lifespan=lifespan)
    app.state.lab = lab
    app.state.manager = manager
    app.state.store = store

    @app.middleware("http")
    async def no_cache(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.exception_handler(BusyError)
    async def busy_handler(request: Request, error: BusyError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @app.exception_handler(InvalidBoardError)
    async def board_handler(request: Request, error: InvalidBoardError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(ValueError)
    async def value_handler(request: Request, error: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(error)})

    @app.exception_handler(FileExistsError)
    async def exists_handler(request: Request, error: FileExistsError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @app.get("/api/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": __version__,
            "busy": lock.busy,
            "active": active_label(manager),
        }

    @app.get("/api/catalog")
    def get_catalog() -> dict[str, object]:
        return catalog(paths.data_dir)

    @app.get("/api/datasets/{name}")
    def get_dataset(name: str) -> dict[str, object]:
        try:
            return {"name": name, "puzzles": dataset_puzzles(name, paths.data_dir)}
        except FileNotFoundError as error:
            raise HTTPException(404, str(error)) from error

    @app.post("/api/solve")
    def solve(request: SolveRequest) -> dict[str, object]:
        return lab.solve(
            request.grid,
            request.algorithm,
            timeout=request.timeout,
            seed=request.seed,
            max_iterations=request.max_iterations,
            max_restarts=request.max_restarts,
        )

    @app.post("/api/replay")
    def replay(request: ReplayRequest) -> dict[str, object]:
        return lab.replay(
            request.grid,
            request.algorithm,
            timeout=request.timeout,
            max_events=request.max_events,
        )

    @app.post("/api/jobs/compare")
    def start_compare(request: CompareRequest) -> dict[str, object]:
        job = manager.start_compare(
            request.grid,
            request.algorithms,
            timeout=request.timeout,
            repeat=request.repeat,
            seed=request.seed,
            label=request.label,
            max_iterations=request.max_iterations,
            max_restarts=request.max_restarts,
        )
        return job.snapshot()

    @app.post("/api/jobs/benchmark")
    def start_benchmark(request: BenchmarkRequest) -> dict[str, object]:
        try:
            job = manager.start_benchmark(
                datasets=request.datasets,
                algorithms=request.algorithms,
                timeout=request.timeout,
                repeat=request.repeat,
                seed=request.seed,
                limit=request.limit,
                name=request.name,
            )
        except FileNotFoundError as error:
            raise HTTPException(404, str(error)) from error
        return job.snapshot()

    @app.get("/api/jobs/active")
    def get_active() -> dict[str, object]:
        job = manager.active
        return {"job": job.snapshot() if job else None}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, object]:
        try:
            return manager.get(job_id).snapshot()
        except KeyError as error:
            raise HTTPException(404, "rodada não encontrada.") from error

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, object]:
        try:
            return manager.cancel(job_id).snapshot()
        except KeyError as error:
            raise HTTPException(404, "rodada não encontrada.") from error

    def find_run(run_id: str):
        try:
            return store.get(run_id)
        except KeyError as error:
            raise HTTPException(404, "resultado não encontrado.") from error

    @app.get("/api/results")
    def list_results() -> dict[str, object]:
        return {"runs": [describe(run) for run in store.runs()]}

    @app.get("/api/results/{run_id}")
    def get_summary(
        run_id: str, dataset: str | None = None, difficulty: str | None = None
    ) -> dict[str, object]:
        return summary(find_run(run_id), dataset or None, difficulty or None)

    @app.get("/api/results/{run_id}/rows")
    def get_rows(
        run_id: str,
        q: str = "",
        offset: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=500),
        algorithm: str | None = None,
    ) -> dict[str, object]:
        return search_rows(find_run(run_id), q, offset, limit, algorithm or None)

    @app.get("/api/results/{run_id}/files/{kind}")
    def get_file(run_id: str, kind: str) -> FileResponse:
        run = find_run(run_id)
        path = {"csv": run.csv_path, "json": run.json_path}.get(kind)
        if path is None or not path.is_file():
            raise HTTPException(404, "arquivo não encontrado.")
        media = "text/csv" if kind == "csv" else "application/json"
        return FileResponse(path, media_type=media, filename=path.name)

    @app.get("/api/results/{run_id}/figures/{name}")
    def get_figure(run_id: str, name: str) -> FileResponse:
        run = find_run(run_id)
        if name not in run.figures():
            raise HTTPException(404, "gráfico não encontrado.")
        return FileResponse(run.figures_dir / name, media_type="image/png")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
