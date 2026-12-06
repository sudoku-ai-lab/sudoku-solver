"""Análise e geração de gráficos a partir dos resultados do benchmark.

Lê um ou mais arquivos CSV gerados por ``python -m sudoku.benchmark``, calcula
estatísticas por algoritmo e por nível de dificuldade e gera gráficos com
Matplotlib em ``experiments/figures/``, além de um resumo numérico em Markdown.

Uso típico:
    python experiments/analyze_benchmark.py
    python experiments/analyze_benchmark.py experiments/results/rodada.csv
    python experiments/analyze_benchmark.py -i results_a.csv results_b.csv -o experiments/figures
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import median

if "MPLCONFIGDIR" not in os.environ:
    os.environ["MPLCONFIGDIR"] = str(Path(tempfile.gettempdir()) / "sudoku-mpl-cache")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from sudoku.benchmark.runner import COLUMNS, ERROR, SOLVED, TIMEOUT, UNSOLVED
from sudoku.solvers import SOLVERS

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULTS_DIR = REPO_ROOT / "experiments" / "results"
DEFAULT_FIGURES_DIR = REPO_ROOT / "experiments" / "figures"

CSP_ALGORITHMS = tuple(SOLVERS.keys())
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
SLICE_ORDER = (
    ("easy50", "easy"),
    ("kaggle-sample", "easy"),
    ("kaggle-sample", "medium"),
    ("kaggle-sample", "hard"),
    ("top95", "hard"),
    ("hardest", "very-hard"),
)
STATUS_COLORS = {
    SOLVED: "#2a9d8f",
    UNSOLVED: "#e9c46a",
    TIMEOUT: "#e76f51",
    ERROR: "#7b2cbf",
}
STATUS_LABELS = {
    SOLVED: "Resolvido",
    UNSOLVED: "Sem solução / limite",
    TIMEOUT: "Tempo esgotado",
    ERROR: "Erro",
}


@dataclass(frozen=True)
class BenchmarkRow:
    """Uma linha normalizada do CSV produzido pelo benchmark."""

    dataset: str
    puzzle_id: str
    difficulty: str
    clues: int
    algorithm: str
    repetition: int
    seed: int
    status: str
    elapsed: float | None
    nodes: int | None
    backtracks: int | None
    iterations: int | None
    initial_conflicts: int | None
    final_conflicts: int | None
    timeout_limit: float


@dataclass(frozen=True)
class AlgorithmSummary:
    """Métricas agregadas de um algoritmo sobre um conjunto de execuções."""

    algorithm: str
    total: int
    solved: int
    unsolved: int
    timeouts: int
    errors: int
    success_rate: float
    elapsed_median: float | None
    elapsed_q1: float | None
    elapsed_q3: float | None
    nodes_median: float | None
    backtracks_median: float | None


def _parse_optional_int(value: str) -> int | None:
    text = value.strip()
    return int(text) if text else None


def _parse_optional_float(value: str) -> float | None:
    text = value.strip()
    return float(text) if text else None


def load_rows(paths: Sequence[Path]) -> list[BenchmarkRow]:
    """Carrega e valida as linhas de um ou mais CSVs do benchmark."""
    if not paths:
        raise ValueError("informe ao menos um arquivo CSV do benchmark.")
    rows: list[BenchmarkRow] = []
    expected = set(COLUMNS)
    for path in paths:
        with path.open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None or not expected.issubset(reader.fieldnames):
                raise ValueError(f"{path} não possui as colunas esperadas do benchmark.")
            for raw in reader:
                rows.append(
                    BenchmarkRow(
                        dataset=raw["dataset"],
                        puzzle_id=raw["puzzle_id"],
                        difficulty=raw["difficulty"],
                        clues=int(raw["clues"]),
                        algorithm=raw["algorithm"],
                        repetition=int(raw["repetition"]),
                        seed=int(raw["seed"]),
                        status=raw["status"],
                        elapsed=_parse_optional_float(raw["elapsed"]),
                        nodes=_parse_optional_int(raw["nodes"]),
                        backtracks=_parse_optional_int(raw["backtracks"]),
                        iterations=_parse_optional_int(raw["iterations"]),
                        initial_conflicts=_parse_optional_int(raw["initial_conflicts"]),
                        final_conflicts=_parse_optional_int(raw["final_conflicts"]),
                        timeout_limit=float(raw["timeout_limit"]),
                    )
                )
    if not rows:
        raise ValueError("os arquivos CSV informados não contêm nenhuma execução.")
    return rows


def ordered_algorithms(rows: Sequence[BenchmarkRow]) -> list[str]:
    """Devolve os algoritmos presentes no CSV em ordem canônica."""
    present = {row.algorithm for row in rows}
    ordered = [name for name in ALGORITHM_ORDER if name in present]
    extras = sorted(present - set(ordered))
    return ordered + extras


def ordered_slices(rows: Sequence[BenchmarkRow]) -> list[tuple[str, str]]:
    """Devolve os pares (conjunto, dificuldade) em ordem crescente de dificuldade."""
    present = {(row.dataset, row.difficulty) for row in rows}
    ordered = [item for item in SLICE_ORDER if item in present]
    extras = sorted(present - set(ordered))
    return ordered + extras


def summarize_algorithm(
    rows: Sequence[BenchmarkRow],
    algorithm: str,
) -> AlgorithmSummary:
    """Agrega taxa de sucesso, tempo e métricas de busca de um algoritmo."""
    subset = [row for row in rows if row.algorithm == algorithm]
    total = len(subset)
    solved_rows = [row for row in subset if row.status == SOLVED]
    unsolved = sum(1 for row in subset if row.status == UNSOLVED)
    timeouts = sum(1 for row in subset if row.status == TIMEOUT)
    errors = sum(1 for row in subset if row.status == ERROR)

    elapsed_values = [row.elapsed for row in solved_rows if row.elapsed is not None]
    nodes_values = [row.nodes for row in solved_rows if row.nodes is not None]
    backtracks_values = [row.backtracks for row in solved_rows if row.backtracks is not None]

    if elapsed_values:
        q1, med, q3 = np.percentile(elapsed_values, [25, 50, 75])
        elapsed_q1, elapsed_median, elapsed_q3 = float(q1), float(med), float(q3)
    else:
        elapsed_q1 = elapsed_median = elapsed_q3 = None

    return AlgorithmSummary(
        algorithm=algorithm,
        total=total,
        solved=len(solved_rows),
        unsolved=unsolved,
        timeouts=timeouts,
        errors=errors,
        success_rate=(100.0 * len(solved_rows) / total) if total else 0.0,
        elapsed_median=elapsed_median,
        elapsed_q1=elapsed_q1,
        elapsed_q3=elapsed_q3,
        nodes_median=float(median(nodes_values)) if nodes_values else None,
        backtracks_median=float(median(backtracks_values)) if backtracks_values else None,
    )


def _algorithm_color(algorithm: str) -> str:
    if algorithm == "backtracking":
        return "#6c757d"
    if algorithm.startswith("forward-checking"):
        return "#2a9d8f"
    if algorithm.startswith("ac3"):
        return "#264653"
    if algorithm == "min-conflicts":
        return "#e76f51"
    if algorithm == "ortools":
        return "#1d3557"
    return "#457b9d"


def _boxplot_orientation_kwargs() -> dict[str, object]:
    version_parts = tuple(int(part) for part in matplotlib.__version__.split(".")[:2])
    if version_parts >= (3, 10):
        return {"orientation": "horizontal"}
    return {"vert": False}


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
            "font.size": 10,
        }
    )


def plot_runtime_by_algorithm(rows: Sequence[BenchmarkRow], output_path: Path) -> Path:
    """Gera boxplot horizontal dos tempos de execução (escala logarítmica)."""
    algorithms = ordered_algorithms(rows)
    summaries = {alg: summarize_algorithm(rows, alg) for alg in algorithms}
    # Exibe de cima para baixo na ordem canônica.
    display = list(reversed(algorithms))

    data: list[list[float]] = []
    labels: list[str] = []
    colors: list[str] = []
    for alg in display:
        summary = summaries[alg]
        times_ms = [
            row.elapsed * 1000.0
            for row in rows
            if row.algorithm == alg and row.status == SOLVED and row.elapsed is not None
        ]
        # Mantém posição no gráfico mesmo sem execuções resolvidas.
        data.append(times_ms if times_ms else [np.nan])
        labels.append(f"{alg} ({summary.solved}/{summary.total})")
        colors.append(_algorithm_color(alg))

    fig, ax = plt.subplots(figsize=(11, max(5.2, 0.52 * len(display) + 1.5)))
    valid_indices = [i for i, values in enumerate(data) if not np.isnan(values[0])]
    if valid_indices:
        box = ax.boxplot(
            [data[i] for i in valid_indices],
            positions=[i + 1 for i in valid_indices],
            patch_artist=True,
            tick_labels=[labels[i] for i in valid_indices],
            flierprops={"marker": "o", "markersize": 3, "alpha": 0.35},
            medianprops={"color": "#111111", "linewidth": 1.8},
            **_boxplot_orientation_kwargs(),
        )
        for patch, idx in zip(box["boxes"], valid_indices, strict=True):
            patch.set_facecolor(colors[idx])
            patch.set_alpha(0.75)

    ax.set_yticks(range(1, len(display) + 1))
    ax.set_yticklabels(labels)
    ax.set_xscale("log")
    ax.set_xlabel("Tempo de execução das instâncias resolvidas (ms, escala log)")
    ax.set_title("Distribuição do tempo de execução por abordagem")
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:g}"))
    fig.text(
        0.5,
        0.01,
        "Entre parênteses: resolvidos/total. "
        "Execuções com timeout ou sem solução não entram na distribuição.",
        ha="center",
        fontsize=8.5,
        color="#444444",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def plot_success_rates(rows: Sequence[BenchmarkRow], output_path: Path) -> Path:
    """Gera gráfico de barras empilhadas com taxas de sucesso e desfechos."""
    algorithms = list(reversed(ordered_algorithms(rows)))
    summaries = [summarize_algorithm(rows, alg) for alg in algorithms]

    fig, ax = plt.subplots(figsize=(10.5, max(4.8, 0.48 * len(algorithms) + 1.4)))
    y = np.arange(len(algorithms))
    left = np.zeros(len(algorithms))

    counts_by_status = {
        SOLVED: np.array([s.solved for s in summaries], dtype=float),
        UNSOLVED: np.array([s.unsolved for s in summaries], dtype=float),
        TIMEOUT: np.array([s.timeouts for s in summaries], dtype=float),
        ERROR: np.array([s.errors for s in summaries], dtype=float),
    }
    totals = np.array([max(s.total, 1) for s in summaries], dtype=float)

    for status in (SOLVED, UNSOLVED, TIMEOUT, ERROR):
        values = 100.0 * counts_by_status[status] / totals
        if np.any(values > 0):
            ax.barh(
                y,
                values,
                left=left,
                color=STATUS_COLORS[status],
                label=STATUS_LABELS[status],
                height=0.68,
            )
            left += values

    for idx, summary in enumerate(summaries):
        ax.text(
            101.2,
            idx,
            f"{summary.success_rate:.1f}% ({summary.solved}/{summary.total})",
            va="center",
            fontsize=8.8,
            color="#222222",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(algorithms)
    ax.set_xlim(0, 122)
    ax.set_xlabel("Percentual das execuções (%)")
    ax.set_title("Taxa de sucesso e desfechos por abordagem")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.11), ncol=4, frameon=False)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def plot_csp_search_metrics(rows: Sequence[BenchmarkRow], output_path: Path) -> Path:
    """Compara nós expandidos e retrocessos entre os solvers CSP equivalentes."""
    present = set(ordered_algorithms(rows))
    csp_algs = [alg for alg in reversed(CSP_ALGORITHMS) if alg in present]
    if not csp_algs:
        csp_algs = list(reversed(ordered_algorithms(rows)))

    fig, (ax_nodes, ax_bt) = plt.subplots(
        1, 2, figsize=(14, max(5.0, 0.54 * len(csp_algs) + 1.5)), sharey=True
    )
    y = np.arange(len(csp_algs))

    for ax, field, xlabel, title in (
        (ax_nodes, "nodes", "Nós expandidos (escala symlog)", "Nós expandidos (mediana e IIQ)"),
        (ax_bt, "backtracks", "Retrocessos (escala symlog)", "Retrocessos (mediana e IIQ)"),
    ):
        medians = []
        upper_bounds = []
        err_low = []
        err_high = []
        colors = []
        solved_counts = []
        for alg in csp_algs:
            summary = summarize_algorithm(rows, alg)
            solved_counts.append(f"{summary.solved}/{summary.total}")
            vals = [
                getattr(row, field)
                for row in rows
                if row.algorithm == alg and row.status == SOLVED and getattr(row, field) is not None
            ]
            if vals:
                q1, med, q3 = np.percentile(vals, [25, 50, 75])
                medians.append(float(med))
                upper_bounds.append(float(q3))
                err_low.append(float(med - q1))
                err_high.append(float(q3 - med))
            else:
                medians.append(0.0)
                upper_bounds.append(0.0)
                err_low.append(0.0)
                err_high.append(0.0)
            colors.append(_algorithm_color(alg))

        ax.barh(y, medians, color=colors, alpha=0.82, height=0.64)
        ax.errorbar(
            medians,
            y,
            xerr=[err_low, err_high],
            fmt="none",
            ecolor="#111111",
            elinewidth=1.4,
            capsize=3,
        )
        ax.set_xscale("symlog", linthresh=1.0)
        max_x = max(upper_bounds, default=1.0)
        ax.set_xlim(left=0, right=max(max_x * 6.5, 20.0))
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        for idx, (med, q3, count_text) in enumerate(
            zip(medians, upper_bounds, solved_counts, strict=True)
        ):
            anchor = max(med, q3)
            pos = anchor * 1.25 + 0.6 if anchor > 0 else 0.8
            ax.text(
                pos,
                idx,
                f"{int(round(med)):,} ({count_text})".replace(",", "."),
                va="center",
                fontsize=8,
                color="#111111",
            )

    ax_nodes.set_yticks(y)
    ax_nodes.set_yticklabels(csp_algs)
    fig.suptitle("Comparação de métricas de busca equivalentes (apenas solvers CSP)", fontsize=12)
    fig.text(
        0.5,
        0.01,
        "Nota: min-conflicts (trocas/reinícios) e ortools (ramos/conflitos do CP-SAT) "
        "usam definições distintas de nós e não são comparáveis diretamente aqui.",
        ha="center",
        fontsize=8.3,
        color="#444444",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def plot_difficulty_comparison(rows: Sequence[BenchmarkRow], output_path: Path) -> Path:
    """Gera mapas de calor de taxa de sucesso e tempo mediano por dificuldade."""
    algorithms = ordered_algorithms(rows)
    slices = ordered_slices(rows)
    slice_labels = [
        f"{'kaggle' if dataset == 'kaggle-sample' else dataset}\n({difficulty})"
        for dataset, difficulty in slices
    ]

    success_matrix = np.zeros((len(algorithms), len(slices)))
    time_matrix = np.full((len(algorithms), len(slices)), np.nan)

    for i, alg in enumerate(algorithms):
        for j, (dataset, difficulty) in enumerate(slices):
            cell_rows = [
                row
                for row in rows
                if row.algorithm == alg and row.dataset == dataset and row.difficulty == difficulty
            ]
            if not cell_rows:
                continue
            solved = [row for row in cell_rows if row.status == SOLVED]
            success_matrix[i, j] = 100.0 * len(solved) / len(cell_rows)
            times_ms = [row.elapsed * 1000.0 for row in solved if row.elapsed is not None]
            if times_ms:
                time_matrix[i, j] = float(median(times_ms))

    fig, (ax_rate, ax_time) = plt.subplots(
        1,
        2,
        figsize=(max(13, 1.9 * len(slices) + 4.5), max(5.6, 0.5 * len(algorithms) + 1.8)),
        sharey=True,
    )

    im_rate = ax_rate.imshow(success_matrix, cmap="YlGn", vmin=0, vmax=100, aspect="auto")
    ax_rate.set_title("Taxa de sucesso (%)")
    ax_rate.set_xticks(np.arange(len(slices)))
    ax_rate.set_xticklabels(slice_labels, fontsize=8.5)
    ax_rate.set_yticks(np.arange(len(algorithms)))
    ax_rate.set_yticklabels(algorithms)
    ax_rate.grid(False)

    for i in range(len(algorithms)):
        for j in range(len(slices)):
            val = success_matrix[i, j]
            color = "white" if val >= 65 else "#111111"
            ax_rate.text(j, i, f"{val:.0f}%", ha="center", va="center", color=color, fontsize=8.5)

    valid_times = time_matrix[~np.isnan(time_matrix)]
    log_times = np.log10(np.where(np.isnan(time_matrix), 1.0, np.maximum(time_matrix, 0.05)))
    vmin = float(np.log10(max(valid_times.min(), 0.05))) if len(valid_times) else -1.0
    vmax = float(np.log10(max(valid_times.max(), 1.0))) if len(valid_times) else 3.0
    masked_log = np.ma.masked_where(np.isnan(time_matrix), log_times)

    cmap_time = plt.get_cmap("YlOrRd").with_extremes(bad="#e9ecef")
    ax_time.imshow(masked_log, cmap=cmap_time, vmin=vmin, vmax=vmax, aspect="auto")
    ax_time.set_title("Tempo mediano dos resolvidos (ms)")
    ax_time.set_xticks(np.arange(len(slices)))
    ax_time.set_xticklabels(slice_labels, fontsize=8.5)
    ax_time.grid(False)

    for i in range(len(algorithms)):
        for j in range(len(slices)):
            val = time_matrix[i, j]
            if np.isnan(val):
                ax_time.text(j, i, "—", ha="center", va="center", color="#555555", fontsize=9)
            else:
                norm = (np.log10(max(val, 0.05)) - vmin) / max(vmax - vmin, 1e-6)
                color = "white" if norm >= 0.6 else "#111111"
                text = f"{val:.1f}" if val < 100 else f"{val:.0f}"
                ax_time.text(j, i, text, ha="center", va="center", color=color, fontsize=8.3)

    fig.colorbar(im_rate, ax=ax_rate, fraction=0.046, pad=0.04)
    fig.suptitle("Desempenho por algoritmo e faixa de dificuldade", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def plot_limitations_and_tradeoffs(rows: Sequence[BenchmarkRow], output_path: Path) -> Path:
    """Ilustra custo por nó nos CSPs e relação entre nº de pistas e dificuldade real."""
    fig, (ax_tradeoff, ax_clues) = plt.subplots(1, 2, figsize=(13.5, 5.4))

    # Painel A: custo da inferência (mediana de nós vs tempo mediano nos CSPs)
    present = set(ordered_algorithms(rows))
    label_offsets = {
        "backtracking": (-68, -16),
        "forward-checking": (8, -12),
        "forward-checking-lcv": (8, 6),
        "forward-checking-mrv": (8, -6),
        "forward-checking-mrv-lcv": (8, 8),
        "ac3": (12, 18),
        "ac3-mrv-lcv": (12, 6),
        "ac3-mrv": (12, -8),
        "ac3-lcv": (12, -20),
    }
    x_points = []
    y_points = []
    for alg in [a for a in CSP_ALGORITHMS if a in present]:
        solved = [
            row
            for row in rows
            if row.algorithm == alg
            and row.status == SOLVED
            and row.nodes is not None
            and row.elapsed is not None
        ]
        if not solved:
            continue
        med_nodes = max(float(median(row.nodes for row in solved if row.nodes is not None)), 1.0)
        med_ms = float(median(row.elapsed * 1000.0 for row in solved if row.elapsed is not None))
        x_points.append(med_nodes)
        y_points.append(med_ms)
        ax_tradeoff.scatter(
            med_nodes,
            med_ms,
            s=85,
            color=_algorithm_color(alg),
            edgecolors="#111111",
            linewidth=0.7,
            zorder=3,
        )
        dx, dy = label_offsets.get(alg, (8, 4))
        ax_tradeoff.annotate(
            alg,
            (med_nodes, med_ms),
            textcoords="offset points",
            xytext=(dx, dy),
            fontsize=8,
            arrowprops={"arrowstyle": "-", "color": "#888888", "lw": 0.6}
            if abs(dx) > 9 or abs(dy) > 9
            else None,
        )

    ax_tradeoff.set_xscale("log")
    ax_tradeoff.set_yscale("log")
    if x_points and y_points:
        ax_tradeoff.set_xlim(min(x_points) * 0.7, max(x_points) * 1.6)
        ax_tradeoff.set_ylim(min(y_points) * 0.7, max(y_points) * 1.4)
    ax_tradeoff.set_xlabel("Mediana de nós expandidos (escala log)")
    ax_tradeoff.set_ylabel("Mediana de tempo (ms, escala log)")
    ax_tradeoff.set_title("Trade-off dos CSPs: redução de nós vs custo por nó")

    # Painel B: número de pistas vs tempo mediano para algoritmos representativos
    representatives = [
        alg
        for alg in (
            "backtracking",
            "forward-checking-mrv",
            "ac3-mrv-lcv",
            "min-conflicts",
            "ortools",
        )
        if alg in present
    ]
    clue_bins = ((17, 25, "17–25"), (26, 30, "26–30"), (31, 35, "31–35"), (36, 81, "36+"))
    x_positions = np.arange(len(clue_bins))

    for alg in representatives:
        y_vals = []
        for low, high, _ in clue_bins:
            bin_rows = [
                row.elapsed * 1000.0
                for row in rows
                if row.algorithm == alg
                and row.status == SOLVED
                and row.elapsed is not None
                and low <= row.clues <= high
            ]
            y_vals.append(float(median(bin_rows)) if bin_rows else np.nan)
        ax_clues.plot(
            x_positions,
            y_vals,
            marker="o",
            linewidth=2,
            label=alg,
            color=_algorithm_color(alg),
        )

    ax_clues.set_yscale("log")
    ax_clues.set_xticks(x_positions)
    ax_clues.set_xticklabels([f"{label} pistas" for _, _, label in clue_bins])
    ax_clues.set_ylabel("Tempo mediano dos resolvidos (ms, escala log)")
    ax_clues.set_title("Tempo por faixa de pistas (algoritmos representativos)")
    ax_clues.legend(fontsize=8.2, frameon=False)

    fig.suptitle("Limitações das abordagens e compromissos de desempenho", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def build_markdown_summary(rows: Sequence[BenchmarkRow]) -> str:
    """Gera tabela resumo em Markdown com as métricas reais do benchmark."""
    algorithms = ordered_algorithms(rows)
    slices = ordered_slices(rows)

    lines = [
        "# Resumo numérico do benchmark",
        "",
        f"Total de execuções analisadas: **{len(rows)}**.",
        "",
        "## Por algoritmo (geral)",
        "",
        "| Algoritmo | Resolvidos | Sem solução | Timeout | Erro | "
        "Taxa de sucesso | Mediana tempo (ms) | Q1–Q3 (ms) | Mediana nós | Mediana retrocessos |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for alg in algorithms:
        s = summarize_algorithm(rows, alg)
        med_ms = f"{s.elapsed_median * 1000:.2f}" if s.elapsed_median is not None else "—"
        iqr = (
            f"{s.elapsed_q1 * 1000:.2f}–{s.elapsed_q3 * 1000:.2f}"
            if s.elapsed_q1 is not None and s.elapsed_q3 is not None
            else "—"
        )
        nodes = f"{s.nodes_median:.0f}" if s.nodes_median is not None else "—"
        bt = f"{s.backtracks_median:.0f}" if s.backtracks_median is not None else "—"
        lines.append(
            f"| `{alg}` | {s.solved}/{s.total} | {s.unsolved} | {s.timeouts} | {s.errors} | "
            f"{s.success_rate:.1f}% | {med_ms} | {iqr} | {nodes} | {bt} |"
        )

    lines += [
        "",
        "## Por conjunto e dificuldade",
        "",
        "| Conjunto | Dificuldade | Algoritmo | Resolvidos | Timeout | "
        "Mediana tempo (ms) | Mediana nós | Mediana retrocessos |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for dataset, difficulty in slices:
        slice_rows = [
            row for row in rows if row.dataset == dataset and row.difficulty == difficulty
        ]
        for alg in algorithms:
            s = summarize_algorithm(slice_rows, alg)
            if s.total == 0:
                continue
            med_ms = f"{s.elapsed_median * 1000:.2f}" if s.elapsed_median is not None else "—"
            nodes = f"{s.nodes_median:.0f}" if s.nodes_median is not None else "—"
            bt = f"{s.backtracks_median:.0f}" if s.backtracks_median is not None else "—"
            lines.append(
                f"| `{dataset}` | `{difficulty}` | `{alg}` | {s.solved}/{s.total} | "
                f"{s.timeouts} | {med_ms} | {nodes} | {bt} |"
            )

    return "\n".join(lines) + "\n"


def generate_all(rows: Sequence[BenchmarkRow], output_dir: Path) -> list[Path]:
    """Gera todas as figuras e o resumo em Markdown no diretório de saída."""
    _configure_style()
    output_dir.mkdir(parents=True, exist_ok=True)
    generated = [
        plot_runtime_by_algorithm(rows, output_dir / "01_tempo_execucao.png"),
        plot_success_rates(rows, output_dir / "02_taxa_sucesso.png"),
        plot_csp_search_metrics(rows, output_dir / "03_metricas_busca_csp.png"),
        plot_difficulty_comparison(rows, output_dir / "04_desempenho_por_dificuldade.png"),
        plot_limitations_and_tradeoffs(rows, output_dir / "05_limitacoes_e_tradeoffs.png"),
    ]
    summary_path = output_dir / "resumo_benchmark.md"
    summary_path.write_text(build_markdown_summary(rows), encoding="utf-8")
    generated.append(summary_path)
    return generated


def find_latest_csv(results_dir: Path) -> Path:
    """Encontra o CSV de benchmark mais recente em ``results_dir``."""
    candidates = sorted(results_dir.glob("*.csv"))
    if not candidates:
        raise FileNotFoundError(
            f"nenhum CSV de benchmark encontrado em {results_dir}; "
            "execute `python -m sudoku.benchmark` primeiro."
        )
    return candidates[-1]


def build_parser() -> argparse.ArgumentParser:
    """Monta o parser de linha de comando para análise dos resultados."""
    parser = argparse.ArgumentParser(
        prog="python experiments/analyze_benchmark.py",
        description="Gera gráficos Matplotlib e resumo estatístico a partir de CSVs do benchmark.",
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        help="arquivos CSV do benchmark (padrão: CSV mais recente em experiments/results/)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=DEFAULT_FIGURES_DIR,
        help="pasta de saída das figuras (padrão: experiments/figures)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada da linha de comando."""
    args = build_parser().parse_args(argv)
    try:
        inputs = args.inputs or [find_latest_csv(DEFAULT_RESULTS_DIR)]
        rows = load_rows(inputs)
    except (OSError, ValueError) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 2

    generated = generate_all(rows, args.output_dir)
    for path in generated:
        print(f"gerado: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
