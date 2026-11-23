"""Testes de fumaça: garantem que o pacote está instalado e importável."""

from importlib.metadata import version

import sudoku


def test_package_is_importable():
    assert sudoku.__name__ == "sudoku"


def test_version_is_defined():
    assert isinstance(sudoku.__version__, str)
    assert sudoku.__version__


def test_installed_version_matches_package():
    """A versão instalada (metadados do pyproject) vem de sudoku.__version__."""
    assert version("sudoku-solver") == sudoku.__version__
