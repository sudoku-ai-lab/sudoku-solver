# AGENTS.md

Guia para agentes de código (Claude, Codex, Copilot etc.) e para quem chega
agora ao projeto. Leia antes de alterar qualquer arquivo.

## Contexto

Projeto da disciplina **IMD3001 — Introdução à Inteligência Artificial**.
O objetivo é **modelar o Sudoku como CSP** e **comparar algoritmos** de
resolução em milhares de puzzles reais. O que importa é a comparação justa e
reprodutível entre as abordagens, não apenas resolver o puzzle.

Modelagem (AIMA, 4ª ed., cap. 5):

- **Variáveis:** 81 casas, indexadas de `0` a `80` em ordem de linha
  (`índice = linha * 9 + coluna`).
- **Domínio:** `{1, …, 9}`.
- **Restrições:** 27 `Alldiff` — 9 linhas, 9 colunas, 9 blocos 3×3.
  Cada casa tem exatamente **20 vizinhos**.

Algoritmos previstos:

| Algoritmo | Papel |
|---|---|
| Backtracking ingênuo | Baseline, sem inferência |
| Backtracking + Forward Checking | Propagação ao atribuir |
| AC-3 | Consistência de arcos (pré-processamento e/ou durante a busca) |
| MRV / LCV | Heurísticas de ordenação de variáveis / valores |
| Min-conflicts | Busca local, como contraponto |
| OR-Tools CP-SAT | **Apenas referência** externa, nunca parte dos solvers do projeto |

Métricas a comparar: tempo de execução, nós expandidos, taxa de sucesso, por
nível de dificuldade.

## Estrutura do repositório

```
src/sudoku/     Pacote Python (modelagem, solvers, utilitários)
tests/          Testes com pytest
experiments/    Scripts que rodam os solvers sobre os datasets e geram gráficos
datasets/       Puzzles (ver datasets/README.md — arquivos grandes não vão pro git)
docs/           Relatório, slides e anotações
```

Usa *src layout*: o código só é importável depois de instalar o pacote
(`pip install -e .`). Não adicione hacks de `sys.path`.

## Ambiente e comandos

Python **3.10+**. Use um ambiente virtual.

```bash
# Criar e ativar o ambiente
python -m venv .venv
source .venv/bin/activate          # Linux/macOS
.venv\Scripts\activate             # Windows (PowerShell/cmd)

# Instalar o pacote em modo editável + ferramentas de dev
pip install -e ".[dev]"

# Para rodar experimentos (matplotlib e OR-Tools)
pip install -e ".[dev,experiments]"
```

| Tarefa | Comando |
|---|---|
| Rodar todos os testes | `python -m pytest` |
| Pular testes lentos | `python -m pytest -m "not slow"` |
| Cobertura | `python -m pytest --cov=sudoku` |
| Lint | `python -m ruff check .` |
| Formatar | `python -m ruff format .` |

Antes de considerar uma tarefa concluída: `python -m pytest` e `python -m ruff check .`
passando. Prefira `python -m pytest` a `pytest`: garante que os testes rodam
com o Python do ambiente virtual ativo, onde o pacote está instalado.

## Convenções de código

- **Identificadores** (funções, classes, variáveis) em **inglês**;
  docstrings, comentários, documentação e mensagens de commit em **português**.
- Type hints em todas as funções públicas.
- Formato de entrada de grade: **string de 81 caracteres**; `0` ou `.` são
  casas vazias. Toda função que lê grades deve aceitar os dois.
- Estruturas que não mudam (unidades, vizinhos de cada casa) são
  **pré-calculadas uma vez** no módulo, não recalculadas a cada chamada.
- Cada solver deve expor a mesma interface, para os experimentos tratarem
  todos da mesma forma: recebe a grade e devolve a solução (ou `None`) junto
  com as métricas (nós expandidos, tempo, sucesso).
- Algoritmos aleatórios (ex.: min-conflicts) recebem `seed` explícita para
  que os resultados sejam reprodutíveis.
- `numpy` é a única dependência obrigatória do pacote. `matplotlib` e
  `ortools` ficam no extra `experiments` e **não** devem ser importados em
  `src/sudoku/` fora de módulos opcionais.
- Ao adicionar uma dependência, atualize o `pyproject.toml` no mesmo commit.

## Testes

- Todo solver precisa de testes que **validem a solução** (respeita as 27
  restrições e preserva as pistas originais), não só que "retornou algo".
- Use puzzles pequenos e conhecidos nos testes rápidos (ex.: alguns de
  `easy50`/`top95`). Testes que rodam muitos puzzles levam `@pytest.mark.slow`.
- Inclua casos de borda: grade já resolvida, grade inválida (pistas
  conflitantes), grade sem solução.

## Dados e resultados

- Não versione o dataset do Kaggle nem outros arquivos grandes: ficam em
  `datasets/raw/` (ignorado pelo git).
- Resultados e figuras gerados vão em `experiments/results/` e
  `experiments/figures/` (também ignorados). Os scripts que os geram é que
  são versionados.

## Fluxo de trabalho

- O trabalho é organizado em tarefas numeradas (`#1`, `#2`, …). Referencie o
  número da tarefa nas mensagens de commit e nos PRs.
- Mudanças pequenas e focadas: uma tarefa por branch/PR.
- Não altere a interface comum dos solvers sem atualizar os experimentos e os
  testes que dependem dela.
