"""Modelagem do Sudoku como problema de satisfação de restrições (CSP).

Seguindo o capítulo 5 do AIMA, um CSP tem variáveis, domínios e restrições.
No Sudoku, as variáveis são as 81 casas da grade, numeradas de 0 a 80
(linha * 9 + coluna). O domínio de uma casa vazia começa com os valores de
1 a 9, e o de uma pista tem só o próprio valor. As restrições são 27 Alldiff,
uma para cada linha, coluna e bloco 3x3: as casas de uma mesma unidade
precisam ter valores diferentes.

A estrutura das restrições é a mesma para qualquer puzzle, então ela fica
pré-calculada neste módulo. Só os domínios dependem do puzzle, e quem os monta
é a classe SudokuCSP.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Usado só nas anotações de tipo. Importar de verdade criaria um ciclo,
    # porque board.py também importa este módulo.
    from sudoku.board import Board

SIZE = 9  # lado da grade
DIGITS = range(1, SIZE + 1)  # valores que uma casa pode receber

# Cada unidade é uma tupla com os índices das 9 casas que ela cobre.
ROWS = tuple(tuple(r * SIZE + c for c in range(SIZE)) for r in range(SIZE))
COLS = tuple(tuple(r * SIZE + c for r in range(SIZE)) for c in range(SIZE))


def _box(b: int) -> tuple[int, ...]:
    """Casas do bloco b, numerado de 0 a 8 da esquerda para a direita e de cima para baixo."""
    top, left = 3 * (b // 3), 3 * (b % 3)  # canto superior esquerdo do bloco
    return tuple((top + dr) * SIZE + left + dc for dr in range(3) for dc in range(3))


BOXES = tuple(_box(b) for b in range(SIZE))

# As 27 restrições Alldiff: primeiro as linhas, depois as colunas e os blocos.
UNITS = ROWS + COLS + BOXES


def _peers_of(cell: int) -> frozenset[int]:
    """Casas que dividem linha, coluna ou bloco com a casa dada.

    A linha e a coluna se cruzam com o bloco, então juntar as três unidades
    contaria algumas casas duas vezes. Usar um conjunto elimina essas
    repetições, e cada casa fica com 20 vizinhos: 8 da linha, 8 da coluna e
    as 4 do bloco que ainda não foram contadas.
    """
    neighbors: set[int] = set()
    for unit in UNITS:
        if cell in unit:
            neighbors.update(unit)
    neighbors.discard(cell)
    return frozenset(neighbors)


# PEERS[i] é o conjunto de vizinhos da casa i, ou seja, as casas que não podem
# ter o mesmo valor que ela. Forward checking e AC-3 trabalham sobre esses pares.
PEERS = tuple(_peers_of(cell) for cell in range(SIZE * SIZE))


class SudokuCSP:
    """Um puzzle de Sudoku escrito como CSP.

    Atributos:
        variables: as 81 casas, de 0 a 80.
        domains: para cada casa, o conjunto de valores que ela ainda pode receber.
        constraints: as 27 unidades Alldiff.
        neighbors: os vizinhos de cada casa (PEERS).

    Só os domínios mudam de um puzzle para outro. Restrições e vizinhos são
    sempre os mesmos e são compartilhados entre todos os objetos, por isso
    não devem ser alterados.

    Os domínios começam completos: uma casa vazia fica com 1 a 9 mesmo que um
    vizinho já tenha algum desses valores. Cortar valores é o trabalho dos
    algoritmos de inferência, como forward checking e AC-3. Deixar isso para
    eles permite medir o efeito de cada um na comparação.
    """

    def __init__(self, board: Board) -> None:
        self.variables = tuple(range(SIZE * SIZE))
        # Cada casa recebe um conjunto próprio. Se todas usassem o mesmo objeto,
        # cortar um valor do domínio de uma casa cortaria de todas.
        self.domains: dict[int, set[int]] = {}
        for var in self.variables:
            value = board.get(*divmod(var, SIZE))
            self.domains[var] = set(DIGITS) if value == 0 else {value}
        self.constraints = UNITS
        self.neighbors = PEERS
