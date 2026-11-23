# Datasets

Puzzles públicos com solução conhecida, usados nos testes e experimentos.

| Conjunto | Origem | Versionado no git? |
|---|---|---|
| `easy50`, `top95`, `hardest` | Peter Norvig — <https://norvig.com/sudoku.html> | Sim (arquivos `.txt` pequenos) |
| 9 Million Sudoku Puzzles and Solutions | Kaggle (`rohanrao/sudoku`) | **Não** — baixe para `datasets/raw/` |

## Formato

Cada puzzle é uma linha de **81 caracteres**, lida linha por linha (da casa
superior esquerda à inferior direita). Dígitos `1`–`9` são valores dados;
`0` ou `.` representam casas vazias.

## Arquivos grandes

O `.gitignore` ignora `datasets/raw/`, `*.csv` e `*.zip` dentro desta pasta.
Para trabalhar com o dataset do Kaggle, baixe o CSV e coloque-o em
`datasets/raw/`. Para versionar uma amostra pequena (ex.: alguns milhares de
puzzles para os experimentos), salve-a como `.txt` no formato acima.
