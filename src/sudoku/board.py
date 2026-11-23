"""Tabuleiro de Sudoku.

Este módulo guarda a grade 9x9 e cuida da leitura e da validação da entrada.
Ele não resolve o puzzle; isso fica a cargo dos solvers.

Na modelagem como CSP, cada casa é uma variável com domínio {1, ..., 9}, e
cada linha, coluna e bloco 3x3 é uma restrição Alldiff (todos os valores
diferentes). Essas 27 restrições aparecem aqui como as "unidades" da grade.
"""

from __future__ import annotations

from collections.abc import Sequence

SIZE = 9  # lado da grade
CELLS = SIZE * SIZE  # total de casas (81)
EMPTY = 0  # valor que representa casa vazia
EMPTY_CHARS = frozenset("0.")  # caracteres aceitos como casa vazia na entrada
DIGIT_CHARS = frozenset("123456789")


class InvalidBoardError(ValueError):
    """Erro para entradas que não formam um tabuleiro válido."""


class GivenCellError(ValueError):
    """Erro ao tentar alterar uma pista, isto é, um número que já veio no puzzle."""


def _build_units() -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Monta as 27 unidades do Sudoku: 9 linhas, 9 colunas e 9 blocos.

    Cada unidade guarda os índices (0 a 80) das suas casas e um texto como
    "na linha 3", usado nas mensagens de erro. Os blocos são numerados de 0
    a 8, da esquerda para a direita e de cima para baixo.
    """
    units = []
    for r in range(SIZE):
        units.append((f"na linha {r}", tuple(r * SIZE + c for c in range(SIZE))))
    for c in range(SIZE):
        units.append((f"na coluna {c}", tuple(r * SIZE + c for r in range(SIZE))))
    for b in range(SIZE):
        # Linha e coluna do canto superior esquerdo do bloco b.
        top, left = 3 * (b // 3), 3 * (b % 3)
        cells = tuple((top + dr) * SIZE + left + dc for dr in range(3) for dc in range(3))
        units.append((f"no bloco {b}", cells))
    return tuple(units)


# As unidades não mudam, então são calculadas uma vez só, ao importar o módulo.
UNITS = _build_units()


def _coords(index: int) -> tuple[int, int]:
    """Converte o índice de uma casa (0 a 80) em (linha, coluna)."""
    return divmod(index, SIZE)


def _index(row: int, col: int) -> int:
    """Converte (linha, coluna) no índice da casa, de 0 a 80.

    A checagem dos limites é necessária. Sem ela, (0, 9) viraria o índice 9,
    que é a casa (1, 0), e um número negativo contaria a partir do fim da lista.
    Nos dois casos o erro passaria despercebido.
    """
    if not (0 <= row < SIZE and 0 <= col < SIZE):
        raise IndexError(f"Coordenada {(row, col)} fora da grade; linha e coluna vão de 0 a 8.")
    return row * SIZE + col


def _is_cell_value(value: object) -> bool:
    """Diz se o valor pode ocupar uma casa: um inteiro de 0 a 9.

    True e False ficam de fora porque, em Python, bool é um tipo de int
    (True vale 1) e passaria na checagem sem querer.
    """
    return isinstance(value, int) and not isinstance(value, bool) and EMPTY <= value <= SIZE


class Board:
    """Grade 9x9 de Sudoku.

    As casas são acessadas por (linha, coluna), com linha e coluna indo de 0
    a 8. Internamente a grade é uma lista de 81 inteiros, em que a casa
    (linha, coluna) fica na posição linha * 9 + coluna e o valor 0 indica
    casa vazia.

    As pistas, que são os números que vieram no puzzle, ficam registradas à
    parte e não podem ser alteradas.

    Exemplo de uso:

    >>> board = Board.from_string("53..7...." + "." * 72)
    >>> board.get(0, 0), board.is_given(0, 0)
    (5, True)
    >>> board.set(0, 2, 4)
    >>> board.get(0, 2)
    4
    """

    def __init__(self, cells: Sequence[int]) -> None:
        """Cria o tabuleiro a partir de uma lista com 81 inteiros.

        Use 0 para casa vazia e 1 a 9 para as pistas. Na maioria dos casos é
        mais prático usar Board.from_string.

        Gera InvalidBoardError se a lista não tiver 81 valores, se algum valor
        estiver fora de 0 a 9 ou se houver pistas repetidas.
        """
        if len(cells) != CELLS:
            raise InvalidBoardError(
                f"O tabuleiro precisa de {CELLS} casas; foram recebidas {len(cells)}."
            )
        for i, value in enumerate(cells):
            if not _is_cell_value(value):
                raise InvalidBoardError(
                    f"Valor inválido {value!r} na posição {i}; use 0 (vazio) ou 1-9."
                )
        # Guarda uma cópia: assim, mudar a lista original depois não altera o tabuleiro.
        self._cells = list(cells)
        # Tudo o que já vem preenchido na criação é pista.
        self._givens = frozenset(i for i, v in enumerate(self._cells) if v != EMPTY)
        self._check_conflicts()

    @classmethod
    def from_string(cls, text: str) -> Board:
        """Lê o tabuleiro de uma string com 81 caracteres.

        A string percorre a grade linha por linha, da casa superior esquerda
        até a inferior direita. Os dígitos de 1 a 9 são pistas, e "0" ou "."
        indicam casa vazia (os arquivos do Norvig usam ".").

        Gera InvalidBoardError se o tamanho estiver errado, se houver algum
        caractere não permitido ou se duas pistas se repetirem na mesma linha,
        coluna ou bloco.
        """
        if not isinstance(text, str):
            raise TypeError(f"Esperada uma string, recebido {type(text).__name__}.")
        if len(text) != CELLS:
            raise InvalidBoardError(
                f"A grade precisa ter exatamente {CELLS} caracteres; "
                f"foram recebidos {len(text)}."
            )
        cells = []
        for i, ch in enumerate(text):
            if ch in EMPTY_CHARS:
                cells.append(EMPTY)
            elif ch in DIGIT_CHARS:
                cells.append(int(ch))
            else:
                row, col = _coords(i)
                raise InvalidBoardError(
                    f"Caractere inválido {ch!r} na posição {i} (linha {row}, coluna {col}); "
                    "use 1-9 para valores e 0 ou . para casas vazias."
                )
        return cls(cells)

    def _check_conflicts(self) -> None:
        """Confere se alguma pista se repete numa mesma linha, coluna ou bloco."""
        for where, unit in UNITS:
            # Para cada valor já visto nesta unidade, a casa onde ele apareceu.
            seen: dict[int, int] = {}
            for i in unit:
                value = self._cells[i]
                if value == EMPTY:
                    continue
                if value in seen:
                    raise InvalidBoardError(
                        f"Conflito entre pistas: o valor {value} aparece mais de uma vez "
                        f"{where}, nas casas {_coords(seen[value])} e {_coords(i)}."
                    )
                seen[value] = i

    @property
    def givens(self) -> frozenset[int]:
        """Índices (0 a 80) das casas que são pistas."""
        return self._givens

    def get(self, row: int, col: int) -> int:
        """Devolve o valor da casa (row, col), ou 0 se ela estiver vazia."""
        return self._cells[_index(row, col)]

    def set(self, row: int, col: int, value: int) -> None:
        """Coloca um valor de 1 a 9 na casa (row, col), ou a esvazia com 0.

        Pistas não podem ser alteradas; tentar isso gera GivenCellError.

        Este método não confere se o valor entra em conflito com outras casas,
        e isso é proposital. Os solvers precisam testar valores e desfazer
        tentativas, e cada algoritmo faz a sua própria checagem de consistência.
        """
        index = _index(row, col)
        if not _is_cell_value(value):
            raise ValueError(f"Valor inválido {value!r}; use 1-9, ou 0 para esvaziar a casa.")
        if index in self._givens:
            raise GivenCellError(
                f"A casa {(row, col)} é uma pista do puzzle original e não pode ser alterada."
            )
        self._cells[index] = value

    def is_given(self, row: int, col: int) -> bool:
        """Diz se a casa (row, col) é uma pista."""
        return _index(row, col) in self._givens

    def to_string(self) -> str:
        """Devolve a grade como 81 caracteres, com 0 nas casas vazias.

        É o mesmo formato aceito por from_string.
        """
        return "".join(str(v) for v in self._cells)

    def __str__(self) -> str:
        """Mostra a grade em 9 linhas, com "." nas casas vazias e os blocos separados."""
        lines = []
        for row in range(SIZE):
            if row in (3, 6):  # divisória entre as faixas de blocos
                lines.append("------+-------+------")
            values = self._cells[row * SIZE : (row + 1) * SIZE]
            chars = [str(v) if v != EMPTY else "." for v in values]
            lines.append(" | ".join(" ".join(chars[i : i + 3]) for i in (0, 3, 6)))
        return "\n".join(lines)

    def __repr__(self) -> str:
        # Mostra o estado atual da grade. Recriar o tabuleiro a partir dessa
        # string trataria como pista também as casas preenchidas depois.
        return f"Board.from_string({self.to_string()!r})"
