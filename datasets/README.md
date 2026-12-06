# Datasets

Puzzles públicos usados nos testes e no benchmark.

| Conjunto | Arquivo | Origem | Puzzles | Dificuldade | Tem solução? |
|---|---|---|---|---|---|
| `easy50` | `norvig/easy50.txt` | Peter Norvig — <https://norvig.com/easy50.txt> | 50 | `easy` | Não |
| `top95` | `norvig/top95.txt` | Peter Norvig — <https://norvig.com/top95.txt> | 95 | `hard` | Não |
| `hardest` | `norvig/hardest.txt` | Peter Norvig — <https://norvig.com/hardest.txt> | 11 | `very-hard` | Não |
| `kaggle-sample` | `samples/kaggle-sample.csv` | Amostra de [9 Million Sudoku Puzzles and Solutions](https://www.kaggle.com/datasets/rohanrao/sudoku) (licença CC0) | 900 | `easy`, `medium`, `hard` | Sim |

Os arquivos do Norvig estão como foram baixados, sem conversão. O CSV completo
do Kaggle (cerca de 1,5 GB) **não** vai para o git: baixe-o para `raw/`.

## Formatos

- `top95` e `hardest`: um puzzle por linha, com 81 caracteres.
- `easy50`: cada puzzle em 9 linhas de 9 dígitos, separados por `========`.
- CSV (Kaggle e amostra): colunas `puzzle` e `solution`; a amostra tem também
  `id`, `source_row`, `clues` e `difficulty`.

Nas grades, `1`–`9` são pistas e `0` ou `.` são casas vazias.

## Critério de dificuldade

- **Norvig:** o rótulo vem da origem. O próprio Norvig apresenta `easy50` como
  fácil, `top95` como difícil e `hardest` como os mais difíceis.
- **Kaggle:** o rótulo vem do número de pistas, que não depende de nenhum
  algoritmo do projeto: `easy` com 36 pistas ou mais, `medium` de 30 a 35 e
  `hard` com 29 ou menos. No arquivo completo, as pistas vão de 23 a 77
  (mediana 37). Menos pistas não garante um puzzle mais difícil; isso é uma
  limitação a considerar na análise.

## Validação

Todo puzzle carregado passa pela leitura do tabuleiro (tamanho, caracteres e
pistas repetidas) e, quando há solução, pelo validador independente. Um puzzle
inválido não entra na lista, mas é informado com arquivo, linha e motivo:

```bash
python -m sudoku.datasets check            # todos os conjuntos
python -m sudoku.datasets check top95      # só um
```

## Amostra do Kaggle

A amostra tem 300 puzzles por faixa, sorteados com semente fixa por amostragem
de reservatório (o arquivo é lido uma única vez). O mesmo CSV com a mesma
semente gera sempre a mesma amostra. Para recriá-la:

```bash
python -m sudoku.datasets sample --source datasets/raw/sudoku.csv --per-level 300 --seed 0
```

O comando grava `samples/kaggle-sample.csv` e `samples/kaggle-sample.json`, que
registra a semente, o tamanho do arquivo de origem, o total de linhas, quantos
puzzles existiam em cada faixa e as linhas inválidas encontradas. Só os puzzles
sorteados passam pela validação completa; o arquivo inteiro não é validado.
