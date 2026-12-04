"""Testes da execução do solver pelo terminal (tarefa #6)."""

import subprocess
import sys

import pytest

from sudoku.cli import EXIT_INVALID_INPUT, EXIT_NO_SOLUTION, EXIT_SOLVED, main

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
CLASSIC_SOLUTION_ROW0 = "5 3 4 | 6 7 8 | 9 1 2"
NO_SOLUTION = "12345678." + "........9" + "." * 63


# --- Execução com sucesso --------------------------------------------------------


def test_solves_puzzle_given_as_argument(capsys):
    code = main([CLASSIC])

    out = capsys.readouterr().out
    assert code == EXIT_SOLVED
    assert "Status: resolvido" in out
    assert CLASSIC_SOLUTION_ROW0 in out


def test_shows_algorithm_and_metrics(capsys):
    main([CLASSIC])

    out = capsys.readouterr().out
    assert "Algoritmo: backtracking" in out
    assert "Nós expandidos: 4208" in out
    assert "Retrocessos: 4157" in out
    assert "Tempo: " in out


def test_solution_is_displayed_as_a_readable_grid(capsys):
    main([CLASSIC])

    solution = capsys.readouterr().out.split("Solução:\n")[1].splitlines()[:11]
    assert len(solution) == 11  # 9 linhas + 2 divisórias de blocos
    assert solution[0] == CLASSIC_SOLUTION_ROW0
    assert solution[3] == "------+-------+------"


def test_accepts_dot_as_empty_cell(capsys):
    code = main([CLASSIC.replace("0", ".")])

    assert code == EXIT_SOLVED
    assert CLASSIC_SOLUTION_ROW0 in capsys.readouterr().out


def test_algorithm_can_be_chosen_explicitly(capsys):
    code = main([CLASSIC, "--algorithm", "backtracking"])

    assert code == EXIT_SOLVED
    assert "Algoritmo: backtracking" in capsys.readouterr().out


def test_reads_first_non_blank_line_of_file(tmp_path, capsys):
    path = tmp_path / "puzzles.txt"
    path.write_text(f"\n  {CLASSIC}  \n{NO_SOLUTION}\n", encoding="utf-8")

    code = main(["--file", str(path)])

    assert code == EXIT_SOLVED
    assert CLASSIC_SOLUTION_ROW0 in capsys.readouterr().out


def test_forward_checking_can_be_chosen(capsys):
    code = main([CLASSIC, "--algorithm", "forward-checking"])

    out = capsys.readouterr().out
    assert code == EXIT_SOLVED
    assert "Algoritmo: forward-checking" in out
    assert CLASSIC_SOLUTION_ROW0 in out


def test_package_runs_as_a_module():
    process = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "sudoku", CLASSIC],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )

    assert process.returncode == EXIT_SOLVED, process.stderr
    assert CLASSIC_SOLUTION_ROW0 in process.stdout


# --- Sem solução ------------------------------------------------------------------


def test_reports_puzzle_without_solution(capsys):
    code = main([NO_SOLUTION])

    out = capsys.readouterr().out
    assert code == EXIT_NO_SOLUTION
    assert "Status: sem solução" in out
    assert "Solução:" not in out


# --- Entradas inválidas -----------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["123"], "81 caracteres"),
        (["x" * 81], "Caractere inválido"),
        (["55" + "0" * 79], "Conflito entre pistas"),
        ([], "informe o puzzle"),
    ],
)
def test_invalid_input_is_reported_without_traceback(argv, message, capsys):
    code = main(argv)

    captured = capsys.readouterr()
    assert code == EXIT_INVALID_INPUT
    assert captured.out == ""
    assert captured.err.startswith("erro: ")
    assert message in captured.err


def test_missing_file_is_reported(tmp_path, capsys):
    code = main(["--file", str(tmp_path / "nao-existe.txt")])

    captured = capsys.readouterr()
    assert code == EXIT_INVALID_INPUT
    assert "não foi possível ler" in captured.err


def test_empty_file_is_reported(tmp_path, capsys):
    path = tmp_path / "vazio.txt"
    path.write_text("\n   \n", encoding="utf-8")

    code = main(["--file", str(path)])

    assert code == EXIT_INVALID_INPUT
    assert "está vazio" in capsys.readouterr().err


def test_puzzle_and_file_together_are_rejected(tmp_path, capsys):
    path = tmp_path / "puzzle.txt"
    path.write_text(CLASSIC, encoding="utf-8")

    code = main([CLASSIC, "--file", str(path)])

    assert code == EXIT_INVALID_INPUT
    assert "não os dois" in capsys.readouterr().err


def test_unknown_algorithm_is_rejected_by_argparse(capsys):
    with pytest.raises(SystemExit) as info:
        main([CLASSIC, "--algorithm", "inexistente"])

    assert info.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


# --- Seleção das configurações CSP (tarefa #12) ----------------------------------


@pytest.mark.parametrize(
    ("argv", "name"),
    [
        ([], "backtracking"),
        (["--inference", "none"], "backtracking"),
        (["--inference", "forward-checking"], "forward-checking"),
        (["-i", "ac3", "--mrv"], "ac3-mrv"),
        (["-i", "forward-checking", "--lcv"], "forward-checking-lcv"),
        (["-i", "ac3", "--mrv", "--lcv"], "ac3-mrv-lcv"),
        (["--algorithm", "ac3-lcv"], "ac3-lcv"),
    ],
)
def test_configuration_can_be_built_from_options(argv, name, capsys):
    code = main([CLASSIC, *argv])

    out = capsys.readouterr().out
    assert code == EXIT_SOLVED
    assert f"Algoritmo: {name}\n" in out
    assert CLASSIC_SOLUTION_ROW0 in out


@pytest.mark.parametrize("flag", ["--mrv", "--lcv"])
def test_heuristics_without_inference_are_rejected(flag, capsys):
    with pytest.raises(SystemExit) as info:
        main([CLASSIC, flag])

    assert info.value.code == EXIT_INVALID_INPUT
    assert "precisam de inferência" in capsys.readouterr().err


def test_algorithm_and_techniques_together_are_rejected(capsys):
    with pytest.raises(SystemExit) as info:
        main([CLASSIC, "--algorithm", "ac3", "--mrv"])

    assert info.value.code == EXIT_INVALID_INPUT
    assert "não os dois" in capsys.readouterr().err
