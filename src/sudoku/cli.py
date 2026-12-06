"""Linha de comando para rodar os solvers.

Exemplos:

    python -m sudoku <81 caracteres>
    python -m sudoku --file datasets/easy50.txt --algorithm backtracking
    python -m sudoku <81 caracteres> --inference ac3 --mrv --lcv

Códigos de saída: 0 quando o puzzle foi resolvido, 1 quando não tem solução e
2 quando a entrada é inválida.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from sudoku import __version__
from sudoku.board import Board
from sudoku.solvers import (
    SOLVERS,
    SolverConfig,
    SolveResult,
    solve_min_conflicts,
)
from sudoku.solvers.config import BACKTRACKING, INFERENCES

EXIT_SOLVED = 0
EXIT_NO_SOLUTION = 1
EXIT_INVALID_INPUT = 2


def build_parser() -> argparse.ArgumentParser:
    """Monta o parser de argumentos da linha de comando."""
    parser = argparse.ArgumentParser(
        prog="sudoku",
        description="Resolve um Sudoku modelado como CSP e mostra a solução com as métricas.",
    )
    parser.add_argument(
        "puzzle",
        nargs="?",
        help="grade com 81 caracteres, linha por linha; use 0 ou . para casas vazias",
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        help="arquivo com o puzzle; usa a primeira linha que não estiver em branco",
    )
    parser.add_argument(
        "-a",
        "--algorithm",
        choices=sorted([*SOLVERS, "min-conflicts"]),
        help=f"configuração pelo nome (padrão: {BACKTRACKING}); não combine com as opções abaixo",
    )
    techniques = parser.add_argument_group(
        "técnicas", "monta a configuração peça por peça, como alternativa a --algorithm"
    )
    techniques.add_argument(
        "-i",
        "--inference",
        choices=INFERENCES,
        help="inferência usada durante a busca (padrão: none)",
    )
    techniques.add_argument("--mrv", action="store_true", help="ativa a heurística MRV")
    techniques.add_argument("--lcv", action="store_true", help="ativa a heurística LCV")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _selected_config(parser: argparse.ArgumentParser, args: argparse.Namespace) -> SolverConfig:
    """Converte as opções de algoritmo em SolverConfig (erro de uso se não fizer sentido)."""
    by_parts = args.inference is not None or args.mrv or args.lcv
    if args.algorithm is not None and by_parts:
        parser.error("use --algorithm ou --inference/--mrv/--lcv, não os dois.")
    if args.algorithm is not None:
        return SolverConfig.from_name(args.algorithm)
    try:
        return SolverConfig(args.inference or "none", args.mrv, args.lcv)
    except ValueError as error:
        parser.error(str(error))


def _read_puzzle_text(puzzle: str | None, file: Path | None) -> str:
    """Obtém o texto do puzzle, vindo do argumento ou do arquivo.

    Gera ValueError com uma mensagem legível se a entrada não for informada, se
    for informada duas vezes ou se o arquivo não puder ser lido.
    """
    if puzzle is not None and file is not None:
        raise ValueError("informe o puzzle como argumento ou com --file, não os dois.")
    if puzzle is not None:
        return puzzle.strip()
    if file is None:
        raise ValueError("informe o puzzle (81 caracteres) ou um arquivo com --file.")
    try:
        text = file.read_text(encoding="utf-8")
    except OSError as error:
        reason = error.strerror or error
        raise ValueError(f"não foi possível ler {str(file)!r}: {reason}.") from error
    except UnicodeDecodeError as error:
        raise ValueError(f"{str(file)!r} não é um arquivo de texto UTF-8.") from error
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    raise ValueError(f"o arquivo {str(file)!r} está vazio.")


def _format_time(seconds: float) -> str:
    """Formata o tempo em milissegundos (abaixo de 1 s) ou segundos."""
    if seconds < 1:
        return f"{seconds * 1000:.2f} ms"
    return f"{seconds:.3f} s"


def format_report(algorithm: str, puzzle: Board, result: SolveResult) -> str:
    """Monta o texto exibido ao final: grade, status, solução e métricas."""
    lines = ["Puzzle:", str(puzzle), "", f"Algoritmo: {algorithm}"]
    if result.solution is None:
        lines.append("Status: sem solução")
    else:
        lines += ["Status: resolvido", "", "Solução:", str(Board.from_string(result.solution))]
    lines += [
        "",
        f"Nós expandidos: {result.nodes}",
        f"Retrocessos: {result.backtracks}",
        f"Tempo: {_format_time(result.elapsed)}",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada. Devolve o código de saída do programa."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.algorithm == "min-conflicts":
        config = None
    else:
        config = _selected_config(parser, args)
    try:
        text = _read_puzzle_text(args.puzzle, args.file)
        board = Board.from_string(text)
    except ValueError as error:  # InvalidBoardError também é um ValueError
        print(f"erro: {error}", file=sys.stderr)
        return EXIT_INVALID_INPUT

    algorithm = "min-conflicts" if config is None else config.name

    if algorithm == "min-conflicts":
        result = solve_min_conflicts(board)
    else:
        result = SOLVERS[algorithm](board)

    print(format_report(algorithm, board, result))
    return EXIT_SOLVED if result.success else EXIT_NO_SOLUTION
