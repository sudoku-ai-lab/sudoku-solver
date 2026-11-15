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

## 👥 Equipe

- Hélio Filho
- Matheus Henrique
- Rafael Fernandes
- Tobias Lopes
