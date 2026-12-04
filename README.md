# 🧩 Sudoku Solver

Projeto desenvolvido para a disciplina **IMD3001 — Introdução à Inteligência Artificial**, com o objetivo de implementar e comparar diferentes algoritmos de resolução de Sudoku utilizando técnicas de **satisfação de restrições (CSP — Constraint Satisfaction Problems)**.

## 🎯 Objetivo

Modelar o Sudoku como um problema de satisfação de restrições e avaliar o desempenho de diferentes abordagens de busca, propagação de restrições e heurísticas na resolução de puzzles com diferentes níveis de dificuldade.

## 🧠 Algoritmos e técnicas

O projeto prevê a implementação e comparação das seguintes abordagens:

- **Backtracking:** algoritmo de busca em profundidade utilizado como solução inicial (baseline).
- **Forward Checking:** propagação de restrições para reduzir os domínios das variáveis.
- **AC-3:** algoritmo de consistência de arcos.
- **MRV (Minimum Remaining Values):** heurística para escolha da próxima variável.
- **LCV (Least Constraining Value):** heurística para ordenação dos valores.
- **Min-Conflicts:** abordagem de busca local para resolução de CSPs.

## 🛠️ Tecnologias

- Python 3
- NumPy
- Matplotlib
- Google OR-Tools (CP-SAT)

## 📊 Avaliação

Os algoritmos serão avaliados utilizando conjuntos públicos de Sudokus, considerando métricas como:

- Tempo de execução;
- Quantidade de nós expandidos;
- Taxa de sucesso na resolução;
- Desempenho em diferentes níveis de dificuldade.

## 🚀 Instalação e testes

Requer Python 3.10+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate      # Linux/macOS

pip install -e ".[dev]"          # pacote + pytest/ruff
pip install -e ".[dev,experiments]"  # + matplotlib e OR-Tools

python -m pytest                 # roda os testes
```

## ⚙️ Configurações dos solvers

Cada solver é uma combinação de inferência (nenhuma, forward checking ou AC-3)
com as heurísticas MRV e LCV, descrita por `SolverConfig`. São 9 configurações:
`backtracking` (puro, sem heurísticas) e `forward-checking` / `ac3`, cada uma com
ou sem `-mrv` e `-lcv`. MRV e LCV exigem inferência.

```bash
python -m sudoku <81 caracteres> --algorithm ac3-mrv-lcv
python -m sudoku <81 caracteres> --inference forward-checking --mrv --lcv
```

```python
from sudoku.solvers import CONFIGS, SolverConfig, solve

result = solve(puzzle, SolverConfig("ac3", mrv=True, lcv=True))  # ou solve(puzzle, "ac3-mrv-lcv")
result.metrics()  # {"success": ..., "nodes": ..., "backtracks": ..., "elapsed": ...}
```

## 📁 Estrutura

```
src/sudoku/     Código do solver
tests/          Testes (pytest)
experiments/    Scripts de experimentos e gráficos
datasets/       Puzzles (ver datasets/README.md)
docs/           Relatório e documentação
```

## 👥 Equipe

- Hélio Filho
- Matheus Henrique
- Rafael Fernandes
- Tobias Lopes
