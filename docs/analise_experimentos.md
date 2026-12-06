# Análise e interpretação dos experimentos

Este documento interpreta os resultados obtidos a partir da execução real do
benchmark automatizado com os 11 algoritmos integrados ao projeto: as 9
configurações CSP sistemáticas (`backtracking`, `forward-checking*` e `ac3*`),
a busca local (`min-conflicts`) e o solver externo de referência (`ortools` CP-SAT).

## 1. Configuração experimental

Os dados analisados foram gerados por [`experiments/run_suite.py`](../experiments/run_suite.py)
sobre o motor oficial de benchmark (`sudoku.benchmark`), com `timeout = 2.0 s`,
`repeat = 1`, `seed = 0` e `num_workers = 1` no OR-Tools, totalizando **1.991
execuções** em **181 puzzles** distribuídos em quatro conjuntos:

- `easy50` (`easy`): todos os 50 puzzles;
- `kaggle-sample` (`easy`, `medium`, `hard`): amostra estratificada com 30 puzzles por faixa (90 no total);
- `top95` (`hard`): 30 primeiros puzzles;
- `hardest` (`very-hard`): todos os 11 puzzles.

Para reproduzir a rodada e regenerar as figuras e o resumo numérico em
[`experiments/figures/resumo_benchmark.md`](../experiments/figures/resumo_benchmark.md):

```bash
python experiments/run_suite.py --timeout 2.0 --top95-limit 30 --kaggle-per-level 30
# ou apenas regenerar os gráficos a partir de um CSV existente:
python experiments/analyze_benchmark.py experiments/results/suite-benchmark.csv
```

---

## 2. Tempo de execução por abordagem

![Distribuição do tempo de execução por abordagem](../experiments/figures/01_tempo_execucao.png)

Os tempos das instâncias resolvidas variam por mais de três ordens de grandeza
(de ~0,2 ms até ~2.000 ms), justificando a visualização em escala logarítmica:

- **`forward-checking-mrv`** obteve a menor mediana global (**0,64 ms**, IIQ:
  `0,48–2,12 ms`), seguido por **`forward-checking-mrv-lcv`** (**0,80 ms**,
  IIQ: `0,60–2,11 ms`). A combinação de poda imediata nos vizinhos com a escolha
  da variável mais restrita resolve quase todos os puzzles antes que a árvore
  de busca cresça.
- **`ortools`** apresentou mediana global de **2,04 ms** (IIQ: `1,84–3,91 ms`)
  e a menor dispersão entre todos os algoritmos nas instâncias difíceis. Em
  puzzles muito fáceis, o custo fixo de montar o `CpModel` e acionar a camada
  C++ fica próximo de ~1,7–2,0 ms, tornando-o mais lento que
  `forward-checking-mrv` (~0,40 ms em `kaggle-sample easy`), mas muito mais
  estável quando a dificuldade sobe (`5,73 ms` em `top95`).
- As variantes com **AC-3** mantiveram medianas estáveis ao redor de
  **3,5–3,8 ms** na maior parte dos puzzles devido ao custo fixo de propagar a
  fila de arcos em Python puro.
- **`backtracking`** (mediana **12,13 ms**, IIQ: `1,72–74,65 ms`) e
  **`min-conflicts`** (mediana **120,94 ms**, IIQ: `36,47–321,59 ms`) exibem
  caudas longas e dezenas de timeouts — lembrar que execuções que estouram o
  limite de 2 s não entram no cálculo da mediana de tempo, o que subestima o
  custo real dessas abordagens nos casos difíceis.

---

## 3. Taxas de sucesso

![Taxa de sucesso e desfechos por abordagem](../experiments/figures/02_taxa_sucesso.png)

| Algoritmo | Resolvidos | Timeout | Taxa de sucesso |
|---|---:|---:|---:|
| `ortools` | 181/181 | 0 | **100,0%** |
| `forward-checking-mrv` | 180/181 | 1 | **99,4%** |
| `forward-checking-mrv-lcv` | 179/181 | 2 | **98,9%** |
| `ac3-mrv` | 177/181 | 4 | **97,8%** |
| `ac3` | 173/181 | 8 | **95,6%** |
| `ac3-mrv-lcv` | 173/181 | 8 | **95,6%** |
| `forward-checking` | 169/181 | 12 | **93,4%** |
| `ac3-lcv` | 168/181 | 13 | **92,8%** |
| `forward-checking-lcv` | 164/181 | 17 | **90,6%** |
| `backtracking` | 161/181 | 20 | **89,0%** |
| `min-conflicts` | 121/181 | 60 | **66,9%** |

Todas as falhas registradas foram por **tempo esgotado (`timeout`)** no limite de
2,0 s (nenhum erro nem solução inválida). O destaque positivo é a proximidade
entre **`forward-checking-mrv`** (**99,4%**) e a referência externa
**`ortools`** (**100,0%**), mostrando que a modelagem CSP bem estruturada com
MRV resolve praticamente todo o conjunto testado dentro de 2 s.

---

## 4. Comparação de métricas de busca equivalentes

![Comparação de métricas de busca equivalentes (apenas solvers CSP)](../experiments/figures/03_metricas_busca_csp.png)

### Critério de equivalência

A comparação direta de `nodes` e `backtracks` só é metodologicamente válida
entre as **9 configurações CSP** do projeto, porque todas compartilham a mesma
definição:
- **`nodes`**: atribuições de dígitos tentadas durante a busca em árvore;
- **`backtracks`**: retrocessos quando uma tentativa falha.

Já **`min-conflicts`** (em que `nodes` conta trocas avaliadas dentro dos blocos
e `backtracks` conta reinícios) e **`ortools`** (que reporta `num_branches` e
`num_conflicts` internos do CP-SAT em C++, frequentemente `0` graças ao
pré-processamento e às propagações globais) **não** medem a mesma unidade de
trabalho e, portanto, não são colocados lado a lado nessa métrica.

### O que os números mostram

- **Baseline (`backtracking`)**: mediana de **1.824 nós** e **1.775 retrocessos**
  (chegando a **89.343 nós** nos poucos puzzles resolvidos de `top95`).
- **Efeito do Forward Checking**: reduz as medianas para **639 nós** e
  **588 retrocessos** (~65% menos trabalho).
- **Salto com MRV (`forward-checking-mrv`)**: derruba as medianas para **63 nós**
  e **13 retrocessos** — redução de **96,5%** nos nós e **99,3%** nos
  retrocessos em relação ao baseline.
- **Efeito do AC-3**: `ac3-mrv` e `ac3-mrv-lcv` atingem a menor árvore de busca,
  com mediana global de **53 nós** e apenas **1 retrocesso** (chegando a **0
  retrocessos** em `kaggle-sample easy` e `medium`).

---

## 5. Desempenho por nível de dificuldade

![Desempenho por algoritmo e faixa de dificuldade](../experiments/figures/04_desempenho_por_dificuldade.png)

A separação por `(conjunto, dificuldade)` revela duas conclusões importantes:

1. **Puzzles fáceis e médios (`easy50`, `kaggle-sample easy/medium/hard`)**:
   - Todos os 9 solvers CSP e o `ortools` atingem **100%** de sucesso em todas
     as quatro faixas.
   - Em `kaggle-sample hard` (≤29 pistas), até o `backtracking` resolve 30/30
     em **39,36 ms**, e `forward-checking-mrv` leva apenas **0,64 ms**.
2. **Contraste entre `kaggle-sample (hard)` e `top95 (hard)` / `hardest (very-hard)`**:
   - Em `top95` (puzzles classicamente difíceis do Norvig), o `backtracking`
     despenca de 100% para **37%** (11/30, mediana **634,74 ms**), `forward-checking`
     cai para **60%**, `ac3` para **73%** e `min-conflicts` para **7%** (2/30).
   - Mesmo em `hardest`, onde todos os CSPs com inferência atingem **100%**
     (11/11), `forward-checking-mrv` (**2,03 ms**) e `forward-checking-mrv-lcv`
     (**1,91 ms**) superam `ortools` (**4,02 ms**) e `ac3-mrv-lcv` (**5,18 ms**).
   - Isso comprova empiricamente a limitação documentada em
     [`datasets/README.md`](../datasets/README.md): **o número de pistas
     sozinho é um indicador fraco de dificuldade** — instâncias do Kaggle com
     menos de 30 pistas exigem muito menos retrocessos do que instâncias
     estruturadas como `top95`.

---

## 6. Limitações identificadas das abordagens

![Limitações das abordagens e compromissos de desempenho](../experiments/figures/05_limitacoes_e_tradeoffs.png)

1. **Explosão combinatória do `backtracking` ingênuo**:
   Sem propagação nem seleção dinâmica de variáveis, o algoritmo visita dezenas
   de milhares de estados em puzzles com pouca propagação trivial (`top95`:
   63% de timeouts em 2 s).
2. **Custo por nó do AC-3 em Python puro vs Forward Checking + MRV**:
   Embora `ac3-mrv` expanda menos nós que `forward-checking-mrv` (53 vs 63 na
   mediana geral; 1.054 vs 3.726 em `top95`), cada chamada de consistência de
   arcos custa significativamente mais caro em tempo de CPU. Por isso, dentro do
   mesmo limite de 2 s em `top95`, `ac3-mrv` sofreu **4 timeouts** contra
   apenas **1** de `forward-checking-mrv` (e `ac3-mrv-lcv` sofreu **8**).
3. **Custo da heurística LCV em domínios pequenos**:
   No Sudoku, o domínio de cada casa tem no máximo 9 valores. Calcular quantos
   valores são eliminados nos vizinhos para cada candidato (LCV) adiciona
   sobrecarga por nó que raramente se paga no tempo total: `forward-checking-lcv`
   (17 timeouts), `ac3-lcv` (13 timeouts) e `ac3-mrv-lcv` (8 timeouts) tiveram
   desempenho pior no relógio do que suas contrapartes sem LCV (`12`, `8` e `4`
   timeouts, respectivamente).
4. **Estagnação do `min-conflicts` em mínimos locais**:
   Mesmo mantendo cada bloco 3×3 como uma permutação válida de `1..9`, o espaço
   de trocas apresenta platôs e mínimos locais profundos. Com limite de 50.000
   iterações por reinício e até 10 reinícios em Python puro, muitas execuções
   estouram o timeout de 2 s antes mesmo de concluir os reinícios — resultando
   em **72%** de sucesso em `easy50`, **27%** em `hardest` e apenas **7%** em
   `top95`.
5. **Contextualização frente ao `ortools` (CP-SAT)**:
   O solver externo de referência atingiu **100%** de sucesso e manteve mediana
   abaixo de **6 ms** até no `top95`, evidenciando o ganho de implementações
   nativas em C++ com propagador global de `AllDifferent`, aprendizado de
   conflitos e reinícios rápidos. Ainda assim, seu custo fixo de construção do
   modelo (~1,7–2,1 ms) faz com que `forward-checking-mrv` em Python puro seja
   mais rápido nos puzzles fáceis, médios e em `hardest`.
