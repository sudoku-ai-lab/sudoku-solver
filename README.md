# 🧩 Sudoku Solver

Projeto desenvolvido para a disciplina **IMD3001 — Introdução à Inteligência Artificial**, com o objetivo de implementar e comparar diferentes algoritmos de resolução de Sudoku utilizando técnicas de **satisfação de restrições (CSP — Constraint Satisfaction Problems)**.

## 🎯 Objetivo

Modelar o Sudoku como um problema de satisfação de restrições e avaliar o desempenho de diferentes abordagens de busca, propagação de restrições e heurísticas na resolução de puzzles com diferentes níveis de dificuldade.

## 🧠 Algoritmos e técnicas

- **Backtracking:** busca em profundidade sem inferência, usada como baseline.
- **Forward Checking:** a cada atribuição, remove o valor dos domínios das casas vizinhas.
- **AC-3:** propaga a consistência de arcos antes da busca e após cada atribuição.
- **MRV (Minimum Remaining Values):** escolhe a casa com menos valores possíveis.
- **LCV (Least Constraining Value):** tenta primeiro o valor que menos restringe os vizinhos.
- **Min-Conflicts:** busca local que mantém os blocos 3x3 válidos e reduz conflitos em linhas e colunas, com limite de iterações e reinícios.
- **OR-Tools CP-SAT:** solver externo, usado **apenas como referência** de comparação.

Backtracking, Forward Checking e AC-3 combinados com MRV e LCV formam 9
configurações de busca. Somadas ao Min-Conflicts e ao OR-Tools, são 11
abordagens comparadas. A explicação de cada uma, das métricas e dos dados está
em [docs/metodologia.md](docs/metodologia.md).

## 🛠️ Tecnologias

- Python 3.10+
- NumPy
- Matplotlib (gráficos)
- Google OR-Tools (CP-SAT, referência)
- pytest e Ruff (testes e lint)

## 🚀 Instalação

Requer **Python 3.10 ou mais novo** (`python --version`) e Git.

```bash
git clone https://github.com/sudoku-ai-lab/sudoku-solver.git
cd sudoku-solver

python -m venv .venv
.venv\Scripts\activate             # Windows (PowerShell ou cmd)
source .venv/bin/activate          # Linux/macOS

pip install -e ".[dev,experiments]"
```

O pacote usa *src layout*, então a instalação com `pip install -e` é
obrigatória: sem ela, `import sudoku` falha. Os extras são opcionais:

| Comando | Instala | Serve para |
|---|---|---|
| `pip install -e .` | o pacote e NumPy | resolver puzzles |
| `pip install -e ".[dev]"` | + pytest e Ruff | rodar testes e lint |
| `pip install -e ".[experiments]"` | + Matplotlib e OR-Tools | gráficos e o solver de referência |

No PowerShell, se a ativação do ambiente for bloqueada, rode antes
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## ▶️ Resolver um puzzle

A grade é uma string de 81 caracteres, linha por linha; `0` ou `.` são casas vazias.

```bash
python -m sudoku 530070000600195000098000060800060003400803001700020006060000280000419005000080079 --algorithm forward-checking-mrv
python -m sudoku <81 caracteres> --inference ac3 --mrv --lcv
python -m sudoku <81 caracteres> --algorithm min-conflicts
python -m sudoku --help                                     # todas as opções
```

A saída mostra a grade, a solução, os nós expandidos, os retrocessos e o
tempo. A solução só é exibida depois de passar por um validador independente
das 27 restrições.

Os nomes aceitos em `--algorithm` são `backtracking`, `forward-checking`,
`ac3`, cada inferência com os sufixos `-mrv`, `-lcv` ou `-mrv-lcv`, e
`min-conflicts`. MRV e LCV exigem inferência.

Também é possível usar como biblioteca:

```python
from sudoku.solvers import SolverConfig, solve

result = solve(puzzle, SolverConfig("ac3", mrv=True, lcv=True))  # ou solve(puzzle, "ac3-mrv-lcv")
result.metrics()  # {"success": ..., "nodes": ..., "backtracks": ..., "elapsed": ...}
```

O Min-Conflicts usa por padrão até 50.000 iterações por reinício e 10
reinícios. Como é uma busca local limitada, `Status: sem solução` significa que
não foi encontrada uma solução dentro desses limites, não que o puzzle não tem
solução.

## ✅ Testes e lint

```bash
python -m pytest                   # todos os testes
python -m pytest -m "not slow"     # pula os testes lentos
python -m ruff check .             # lint
```

Os testes do OR-Tools e dos gráficos são pulados quando o extra `experiments`
não está instalado.

## 📊 Benchmark

O benchmark roda os algoritmos nos mesmos puzzles e salva uma linha por
execução em `experiments/results/<rodada>.csv`, com um `<rodada>.json` ao lado
que registra commit, máquina e parâmetros. Os conjuntos de puzzles estão
descritos em [datasets/README.md](datasets/README.md).

```bash
python -m sudoku.benchmark                                          # tudo, 10 s por execução
python -m sudoku.benchmark -d easy50 hardest -n 5 -t 3              # rodada curta
python -m sudoku.benchmark -a ac3-mrv-lcv min-conflicts ortools -r 3 # 3 repetições
python -m sudoku.benchmark --help                                   # todas as opções
```

As execuções rodam num processo de trabalho separado. Quando uma passa do
limite (`--timeout`), o processo é encerrado e reiniciado, e a linha fica com
`status` igual a `timeout`, sem tempo nem métricas. Os outros valores de
`status` são `solved`, `unsolved` (sem solução, ou o Min-Conflicts desistiu) e
`error` (exceção ou solução que não passou no validador). O `ortools` só
aparece quando o extra `experiments` está instalado.

## 🎬 Demonstração interativa

[docs/demo/index.html](docs/demo/index.html) mostra, passo a passo, as
variáveis, os domínios e as restrições do Sudoku enquanto cada um dos 11
algoritmos trabalha, com a árvore de busca e os retrocessos. Também está
publicada em <https://sudoku-ai-lab.github.io/sudoku-solver/demo/>. É uma
página única em JavaScript: abre direto no navegador, sem instalar nada. As 9
configurações de busca reproduzem as mesmas contagens de nós e retrocessos do
pacote Python.

## 🔁 Reproduzir os experimentos

Os resultados analisados vêm de uma **rodada oficial**, versionada em
[docs/resultados/](docs/resultados/): o CSV com todas as execuções, o JSON com
o registro da rodada, as figuras e o resumo numérico. Para repeti-la (requer o
extra `experiments`; leva cerca de 10 minutos):

```bash
python experiments/run_suite.py --timeout 2.0 --top95-limit 30 --kaggle-per-level 30
```

O script usa todo o `easy50`, os 30 primeiros puzzles de cada faixa do
`kaggle-sample`, os 30 primeiros do `top95` e todo o `hardest`, roda as 11
abordagens com limite de 2 s e semente 0, e grava o CSV e o JSON em
`experiments/results/` e as figuras em `experiments/figures/` (pastas fora do
git). Para regenerar só as figuras a partir de um CSV existente:

```bash
python experiments/analyze_benchmark.py docs/resultados/suite-benchmark.csv -o experiments/figures
```

Nós expandidos e retrocessos se repetem exatamente: os solvers de busca são
determinísticos e o Min-Conflicts e o OR-Tools recebem sementes fixas. Os
tempos mudam de máquina para máquina, então o que se reproduz é o padrão (quem
é mais rápido e onde cada abordagem falha). Puzzles que ficam perto do limite
de 2 s podem ser resolvidos numa máquina e estourar o tempo em outra.

## 📈 Resultados

Na rodada oficial (181 puzzles, limite de 2 s):

- **Forward Checking com MRV** foi a melhor abordagem do projeto: resolveu
  99,4% dos puzzles, com mediana de 0,96 ms. O OR-Tools, usado como
  referência, resolveu 100%, com mediana de 3,64 ms.
- **AC-3** gera as menores árvores de busca, mas o custo de cada propagação o
  deixa cerca de 4 vezes mais lento que o Forward Checking com MRV.
- **MRV** reduziu nós e tempo em todas as combinações; **LCV** aumentou o tempo
  em todas.
- **Min-Conflicts** resolveu só 64%, e o **Backtracking** sem inferência
  falhou em 63% dos puzzles do `top95`.

A análise completa, com gráficos, conclusões e limitações, está em
[docs/analise_experimentos.md](docs/analise_experimentos.md). O roteiro da
apresentação está em [docs/apresentacao.md](docs/apresentacao.md).

## 📁 Estrutura

```
src/sudoku/     Código do pacote (modelagem, solvers, datasets, benchmark)
tests/          Testes (pytest)
experiments/    Scripts da suíte de experimentos e dos gráficos
datasets/       Puzzles (ver datasets/README.md)
docs/           Metodologia, análise, roteiro da apresentação e resultados oficiais
```

## 👥 Equipe

- Hélio Filho
- Matheus Henrique
- Rafael Fernandes
- Tobias Lopes
