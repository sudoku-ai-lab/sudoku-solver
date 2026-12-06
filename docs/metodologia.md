# Metodologia

Este documento explica como o Sudoku foi modelado, o que cada algoritmo faz,
o que cada métrica mede, quais puzzles foram usados e como o benchmark mede as
execuções. Os resultados e as conclusões estão em
[analise_experimentos.md](analise_experimentos.md).

## 1. O Sudoku como CSP

Seguindo o AIMA (4ª ed., cap. 5), um problema de satisfação de restrições tem
três ingredientes:

- **Variáveis:** as 81 casas, numeradas de `0` a `80` linha por linha
  (`índice = linha * 9 + coluna`).
- **Domínio:** cada casa vazia pode receber um valor de `{1, …, 9}`; uma pista
  tem domínio de um só valor.
- **Restrições:** 27 restrições `Alldiff` (todos diferentes): 9 linhas, 9
  colunas e 9 blocos 3×3. Cada casa participa de três delas e tem exatamente
  **20 vizinhos** (casas com quem não pode repetir valor).

Unidades e vizinhos são calculados uma vez, quando o módulo é carregado. Os
domínios das casas vazias começam completos de propósito: cortar valores é
trabalho da inferência, e assim o efeito de cada técnica pode ser medido.

Toda resposta, de qualquer algoritmo, passa por um **validador independente**
que confere as 27 restrições e as pistas originais antes de ser aceita.

## 2. Algoritmos

### Busca sistemática

Todas as variações abaixo são *backtracking*: escolhem uma casa, tentam um
valor, seguem em frente e desfazem a escolha quando chegam a um beco sem saída.
O que muda é quanto trabalho é feito a cada passo para evitar becos.

| Técnica | O que faz | Custo e efeito |
|---|---|---|
| **Backtracking** (baseline) | Preenche as casas na ordem do índice e tenta os valores de 1 a 9; um valor só é aceito se não repete nenhum vizinho já preenchido. | Nenhum custo extra por passo, mas não percebe cedo que uma escolha leva a um beco. |
| **Forward Checking** | Ao atribuir um valor, remove-o do domínio dos 20 vizinhos. Se algum vizinho fica sem valores, a escolha é desfeita na hora. | Detecta becos um passo à frente. |
| **AC-3** | Mantém a consistência de arcos: quando uma casa fica com um único valor, esse valor sai dos vizinhos, o que pode deixar outros vizinhos com um único valor, e assim por diante. Roda sobre a grade inteira antes da busca e depois de cada atribuição. | Corta mais valores que o Forward Checking, mas cada passo custa mais. |
| **MRV** | Escolhe a casa com menos valores restantes (empate: menor índice). | Falha cedo nos pontos mais apertados. Só funciona com inferência, porque sem ela os domínios não diminuem. |
| **LCV** | Ordena os valores da casa pelo número de opções que tirariam dos vizinhos, do menor para o maior (empate: menor valor). | Tenta primeiro o valor mais "folgado". Também exige inferência. |

Combinando inferência (nenhuma, Forward Checking ou AC-3) com MRV e LCV
ligados ou desligados, há **9 configurações**: `backtracking`,
`forward-checking`, `forward-checking-lcv`, `forward-checking-mrv`,
`forward-checking-mrv-lcv`, `ac3`, `ac3-lcv`, `ac3-mrv` e `ac3-mrv-lcv`.
Todas são determinísticas: o mesmo puzzle gera sempre a mesma busca.

No Sudoku, a restrição entre duas casas é só "ser diferente". Por isso, no
AC-3, uma revisão só remove algo quando o vizinho já tem um único valor. A
implementação aproveita isso, mantendo a fila de arcos e a revisão do
algoritmo original.

### Busca local: Min-Conflicts

Em vez de construir a solução casa a casa, o Min-Conflicts começa com a grade
toda preenchida e vai consertando:

1. Cada bloco 3×3 recebe, em ordem aleatória, os dígitos que faltam. Assim os
   blocos já começam válidos e os conflitos só podem estar em linhas e colunas.
2. A cada iteração, sorteia uma casa livre em conflito e avalia todas as trocas
   dela com outra casa livre do mesmo bloco. Faz a troca que deixa menos
   conflitos (empates sorteados).
3. Depois de 50.000 iterações sem chegar a zero conflitos, recomeça com uma
   nova grade aleatória, até 10 vezes.

É um algoritmo **incompleto**: quando desiste, não prova que o puzzle não tem
solução. Recebe uma semente, então a mesma semente gera a mesma sequência.

### Referência externa: OR-Tools CP-SAT

O CP-SAT do Google OR-Tools recebe o mesmo modelo (81 variáveis de 1 a 9,
pistas fixadas e 27 restrições `AllDifferent`) e o resolve com seu próprio
motor em C++, com propagadores globais, aprendizado de conflitos e reinícios.
Ele **não é um algoritmo do projeto**: entra só para dar uma escala de
comparação. Roda com 1 núcleo, para não ter vantagem de paralelismo sobre os
solvers em Python, e com semente fixa. O tempo medido inclui a montagem do
modelo, o que dá a ele um custo fixo de alguns milissegundos.

## 3. Métricas

Cada execução gera uma linha no CSV do benchmark.

| Coluna | Significado |
|---|---|
| `status` | `solved` (resposta aceita pelo validador), `unsolved` (sem solução ou o Min-Conflicts desistiu), `timeout` (passou do limite) ou `error` (exceção ou resposta inválida). |
| `elapsed` | Tempo em segundos medido dentro do solver, da leitura da grade até a resposta. Inclui montar o CSP (ou o modelo do OR-Tools) e a propagação inicial. |
| `nodes` | Busca sistemática: atribuições tentadas. Min-Conflicts: trocas avaliadas. OR-Tools: ramificações (`num_branches`). |
| `backtracks` | Busca sistemática: escolhas desfeitas. Min-Conflicts: reinícios. OR-Tools: conflitos (`num_conflicts`). |
| `iterations`, `initial_conflicts`, `final_conflicts` | Só no Min-Conflicts: trocas feitas e conflitos no começo e no fim. |
| `seed` | Semente derivada da semente base, do puzzle e da repetição. |
| `timeout_limit` | Limite de tempo usado. |

Duas regras valem para toda a análise:

- **Nós e retrocessos só se comparam entre as 9 configurações de busca**, que
  contam a mesma coisa. No Min-Conflicts e no OR-Tools os nomes são os mesmos,
  mas as unidades são outras.
- **Tempo e métricas só existem para execuções resolvidas.** Uma execução que
  estoura o limite não tem números. Por isso uma mediana de tempo favorece quem
  desiste nos casos difíceis, e deve sempre ser lida junto com a taxa de
  sucesso.

## 4. Datasets

Os conjuntos estão descritos em detalhe em
[datasets/README.md](../datasets/README.md). Em resumo:

| Conjunto | Origem | Puzzles | Dificuldade |
|---|---|---:|---|
| `easy50` | Peter Norvig | 50 | `easy` |
| `top95` | Peter Norvig | 95 | `hard` |
| `hardest` | Peter Norvig | 11 | `very-hard` |
| `kaggle-sample` | Amostra do Kaggle "9 Million Sudoku Puzzles" (CC0) | 900 | `easy`, `medium`, `hard` |

Nos conjuntos do Norvig, a dificuldade vem da origem. No Kaggle, vem só do
número de pistas: `easy` com 36 ou mais, `medium` de 30 a 35 e `hard` com 29 ou
menos. Menos pistas não garante um puzzle mais difícil, e os resultados
confirmam isso.

A rodada oficial usa uma suíte balanceada de 181 puzzles: todo o `easy50`, os
30 primeiros de cada faixa do `kaggle-sample`, os 30 primeiros do `top95` e
todo o `hardest`.

## 5. Como o benchmark mede

- **Mesmas condições para todos.** Cada puzzle passa por todas as abordagens
  em sequência, no mesmo processo de trabalho, com o mesmo limite de tempo.
- **Processo separado.** As execuções rodam num processo filho. Se uma passa do
  limite, o processo é encerrado e reiniciado, e a execução vira `timeout`. Um
  algoritmo travado não derruba a rodada.
- **Aquecimento.** Ao iniciar, o processo de trabalho resolve um puzzle simples
  com cada abordagem, para que importações e caches não pesem na primeira
  medição.
- **Validação.** Toda resposta é conferida pelo validador independente; uma
  resposta errada vira `error`.
- **Registro.** Ao lado do CSV, um JSON guarda o commit, se havia alterações
  locais, a versão do Python, a máquina, os parâmetros e os conjuntos usados.

Os comandos para repetir a rodada oficial estão no [README](../README.md).
