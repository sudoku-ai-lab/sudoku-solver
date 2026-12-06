# Análise e interpretação dos experimentos

Este documento interpreta a **rodada oficial** do benchmark com as 11
abordagens do projeto: as 9 configurações de busca sistemática
(`backtracking`, `forward-checking*` e `ac3*`), a busca local
(`min-conflicts`) e o solver externo de referência (`ortools` CP-SAT). O que
cada algoritmo faz e o que cada métrica mede está em
[metodologia.md](metodologia.md).

## 1. Configuração experimental

Todos os números deste documento saem dos arquivos de
[`resultados/`](resultados/):

- [`suite-benchmark.csv`](resultados/suite-benchmark.csv): uma linha por
  execução (1.991 linhas);
- [`suite-benchmark.json`](resultados/suite-benchmark.json): registro da
  rodada (commit, máquina, parâmetros);
- [`resumo_benchmark.md`](resultados/resumo_benchmark.md): tabelas por
  algoritmo e por conjunto e dificuldade;
- as 5 figuras usadas abaixo.

A rodada foi feita com [`experiments/run_suite.py`](../experiments/run_suite.py)
em 06/12/2026, no commit `b65303d` (as alterações locais registradas no JSON
eram só desta documentação, sem mudança de código), em Windows 11 com
processador Intel de 12ª geração e Python 3.14.3. Parâmetros: limite de **2 s**
por execução, **1 repetição**, semente **0**, OR-Tools com 1 núcleo. São
**181 puzzles** em quatro conjuntos:

- `easy50` (`easy`): todos os 50 puzzles;
- `kaggle-sample` (`easy`, `medium`, `hard`): os 30 primeiros de cada faixa (90 no total);
- `top95` (`hard`): os 30 primeiros;
- `hardest` (`very-hard`): todos os 11.

Para repetir a rodada, veja a seção "Reproduzir os experimentos" do
[README](../README.md).

## 2. Tempo de execução

![Distribuição do tempo de execução por abordagem](resultados/01_tempo_execucao.png)

Os tempos das execuções resolvidas vão de ~0,2 ms a ~2.000 ms, por isso a
escala é logarítmica. A mediana só considera execuções resolvidas; quem estoura
o limite não entra.

| Algoritmo | Mediana (ms) | Q1–Q3 (ms) |
|---|---:|---:|
| `forward-checking-mrv` | **0,96** | 0,52–2,65 |
| `forward-checking-mrv-lcv` | 1,13 | 0,64–2,51 |
| `forward-checking` | 2,73 | 0,95–12,95 |
| `ortools` | 3,64 | 2,58–6,08 |
| `forward-checking-lcv` | 3,89 | 1,01–18,25 |
| `ac3*` (4 variantes) | 5,1–5,6 | ~3,5–10 |
| `backtracking` | 16,99 | 2,60–101,07 |
| `min-conflicts` | 157,16 | 53,28–458,36 |

- **Forward Checking com MRV** é o mais rápido da rodada. A poda imediata nos
  vizinhos, somada à escolha da casa mais apertada, resolve quase todos os
  puzzles antes que a árvore de busca cresça.
- **OR-Tools** tem um custo fixo de 2–3 ms para montar o modelo e chamar o
  motor em C++. Nos puzzles fáceis isso o deixa mais lento que o Forward
  Checking com MRV; nos difíceis ele quase não muda (8,17 ms de mediana no
  `top95`).
- As variantes com **AC-3** ficam estáveis em 4–6 ms nos puzzles fáceis e
  médios: propagar a fila de arcos em Python custa caro mesmo quando há pouco
  a cortar.
- **Backtracking** e **Min-Conflicts** têm caudas longas e dezenas de
  timeouts. Como os timeouts ficam fora da mediana, ela subestima o custo real
  dessas abordagens.

## 3. Taxas de sucesso

![Taxa de sucesso e desfechos por abordagem](resultados/02_taxa_sucesso.png)

| Algoritmo | Resolvidos | Timeout | Taxa de sucesso |
|---|---:|---:|---:|
| `ortools` | 181/181 | 0 | **100,0%** |
| `forward-checking-mrv` | 180/181 | 1 | **99,4%** |
| `forward-checking-mrv-lcv` | 177/181 | 4 | 97,8% |
| `ac3-mrv` | 174/181 | 7 | 96,1% |
| `ac3` | 173/181 | 8 | 95,6% |
| `ac3-mrv-lcv` | 172/181 | 9 | 95,0% |
| `forward-checking` | 168/181 | 13 | 92,8% |
| `ac3-lcv` | 168/181 | 13 | 92,8% |
| `forward-checking-lcv` | 163/181 | 18 | 90,1% |
| `backtracking` | 158/181 | 23 | 87,3% |
| `min-conflicts` | 116/181 | 65 | 64,1% |

Todas as falhas foram por **tempo esgotado** no limite de 2 s: nenhuma
execução terminou com erro ou com resposta inválida. O Forward Checking com
MRV fica a um puzzle do OR-Tools (falhou só no `top95-006`).

## 4. Métricas de busca

![Comparação de métricas de busca equivalentes (apenas solvers CSP)](resultados/03_metricas_busca_csp.png)

### Critério de equivalência

Nós e retrocessos só se comparam entre as **9 configurações de busca**, que
contam a mesma coisa: `nodes` são atribuições tentadas e `backtracks` são
escolhas desfeitas. No `min-conflicts` (trocas avaliadas e reinícios) e no
`ortools` (ramificações e conflitos internos do CP-SAT) as unidades são
outras, por isso eles ficam fora do gráfico. Vale notar que o OR-Tools
resolveu 179 dos 181 puzzles **sem nenhuma ramificação**: a propagação do
modelo bastou.

### Comparação justa: só puzzles que todos resolveram

O gráfico usa, para cada algoritmo, as execuções que *ele* resolveu. Como o
`backtracking` falha justamente nos puzzles mais difíceis, a mediana dele fica
mais baixa do que seria. Para comparar sem esse viés, a tabela abaixo usa só
os **158 puzzles resolvidos pelas 9 configurações**:

| Algoritmo | Nós (total) | Redução vs. baseline | Tempo total (ms) |
|---|---:|---:|---:|
| `backtracking` | 2.674.531 | — | 26.563 |
| `forward-checking` | 819.675 | 69,4% | 3.506 |
| `forward-checking-lcv` | 811.626 | 69,7% | 5.995 |
| `forward-checking-mrv` | 66.658 | 97,5% | **670** |
| `forward-checking-mrv-lcv` | 78.691 | 97,1% | 1.010 |
| `ac3` | 34.655 | 98,7% | 2.648 |
| `ac3-lcv` | 38.752 | 98,6% | 3.315 |
| `ac3-mrv` | **32.644** | **98,8%** | 2.579 |
| `ac3-mrv-lcv` | 37.242 | 98,6% | 3.154 |

- **Forward Checking** corta cerca de 70% dos nós do baseline.
- **MRV** é o maior salto: com Forward Checking, chega a 97,5% menos nós.
- **AC-3** gera a menor árvore. Num puzzle de Sudoku, o mínimo de nós é o
  número de casas vazias (uma atribuição por casa, sem erro). O `ac3-mrv`
  chegou a esse mínimo em 78 dos 174 puzzles que resolveu.
- **Menos nós não é menos tempo.** O `ac3-mrv` faz metade dos nós do
  `forward-checking-mrv` e leva quase 4 vezes mais tempo.

## 5. Desempenho por dificuldade

![Desempenho por algoritmo e faixa de dificuldade](resultados/04_desempenho_por_dificuldade.png)

1. **Kaggle (`easy`, `medium`, `hard`):** as 9 configurações de busca e o
   OR-Tools resolvem 100% nas três faixas. Até o `backtracking` resolve os 30
   do `kaggle-sample hard`, com mediana de 62 ms; o `forward-checking-mrv` leva
   0,8 ms.
2. **`top95` e `hardest`:** é onde as abordagens se separam.
   - No `top95`, o `backtracking` cai para **37%** (11/30), o
     `forward-checking` para 57% e o `ac3` para 73%. Com MRV, o Forward
     Checking resolve 29/30 e o AC-3 23/30. O `min-conflicts` resolve 1/30.
   - No `hardest`, todas as configurações com inferência resolvem 11/11, e o
     Forward Checking com MRV (2–3 ms) é mais rápido que o OR-Tools (6 ms).
3. **Rótulos de dificuldade não se comparam entre fontes.** O `kaggle-sample
   hard` (29 pistas ou menos) é muito mais fácil que o `top95 hard`: o
   `backtracking` precisa de uma mediana de 5.764 nós no primeiro e de 89.343
   no segundo (e só nos 11 que resolveu). Até o `easy50` do Norvig exige mais
   nós que o `kaggle-sample medium`. Isso confirma a limitação descrita em
   [`datasets/README.md`](../datasets/README.md): **o número de pistas sozinho
   é um indicador fraco de dificuldade**.

## 6. Limitações das abordagens

![Limitações das abordagens e compromissos de desempenho](resultados/05_limitacoes_e_tradeoffs.png)

1. **Explosão combinatória do `backtracking`.** Sem propagação nem escolha
   dinâmica da casa, ele visita dezenas de milhares de estados nos puzzles com
   pouca propagação trivial (63% de timeouts no `top95`).
2. **Custo por nó do AC-3 em Python.** O AC-3 expande menos nós que o Forward
   Checking, mas cada nó custa mais. No `top95`, o `ac3-mrv` teve 7 timeouts
   contra 1 do `forward-checking-mrv`.
3. **LCV não compensa no Sudoku.** O domínio tem no máximo 9 valores, e medir o
   impacto de cada valor nos vizinhos custa mais do que economiza. Nos 158
   puzzles comuns, ligar o LCV **aumentou o tempo total em todas as quatro
   combinações** (por exemplo, de 670 ms para 1.010 ms com Forward Checking e
   MRV) e só reduziu os nós no Forward Checking sem MRV, e pouco (1%). Em
   timeouts: `forward-checking-lcv` 18 contra 13, `ac3-lcv` 13 contra 8,
   `ac3-mrv-lcv` 9 contra 7, `forward-checking-mrv-lcv` 4 contra 1.
4. **Mínimos locais no `min-conflicts`.** Mesmo com os blocos sempre válidos,
   o espaço de trocas tem platôs e mínimos locais profundos. Em Python, com até
   50.000 iterações por reinício, todas as 65 falhas estouraram os 2 s antes de
   esgotar os reinícios. Resolveu 66% do `easy50`, 77% do `kaggle-sample hard`,
   27% do `hardest` e 3% do `top95`.
5. **O OR-Tools como escala.** Com propagadores globais de `AllDifferent`,
   aprendizado de conflitos e código nativo em C++, a referência resolveu 100%
   com mediana abaixo de 9 ms em todas as faixas. Ainda assim, por causa do
   custo fixo de montar o modelo, o `forward-checking-mrv` em Python puro é
   mais rápido nos puzzles do Kaggle, no `easy50` e no `hardest`.

## 7. Limitações do experimento

Os resultados acima valem dentro destes limites:

- **Uma única repetição e uma única máquina.** Os tempos variam entre
  execuções e entre computadores. Nós e retrocessos não variam: uma segunda
  rodada completa na mesma máquina reproduziu exatamente esses valores nas
  1.820 execuções resolvidas nas duas.
- **Limite de 2 s.** Corta as caudas das abordagens lentas. Um puzzle perto do
  limite pode ser resolvido numa rodada e estourar o tempo em outra. Na segunda
  rodada, 17 das 1.991 execuções (0,9%) trocaram entre resolvido e timeout,
  espalhadas entre os algoritmos (inclusive uma do `forward-checking-mrv`).
  As taxas de sucesso devem ser lidas com essa margem de um ou dois puzzles.
- **Medianas só dos resolvidos.** Favorecem quem desiste nos casos difíceis.
  Por isso a seção 4 também compara os algoritmos nos puzzles que todos
  resolveram.
- **Amostra.** Só 30 dos 95 puzzles do `top95` e 30 de cada faixa do Kaggle.
  As faixas do Kaggle vêm só do número de pistas.
- **Linguagens diferentes.** Os solvers do projeto são Python puro; o OR-Tools
  é C++. A comparação de tempo com ele mostra escala, não qualidade do
  algoritmo.

## 8. Conclusões

1. **Inferência e ordenação de variáveis valem mais que tudo.** O Forward
   Checking com MRV resolveu 99,4% dos puzzles, com mediana abaixo de 1 ms e o
   menor tempo total da rodada. É a melhor abordagem do projeto.
2. **Menos nós não é sinônimo de mais rápido.** O AC-3 gera as menores árvores
   de busca, muitas vezes sem nenhum erro, mas o custo de cada propagação em
   Python o deixa cerca de 4 vezes mais lento que o Forward Checking com MRV.
3. **MRV ajuda sempre; LCV não.** O MRV derrubou nós e tempo em todas as
   combinações. O LCV aumentou o tempo em todas, porque no Sudoku há poucos
   valores para ordenar.
4. **Busca local não é a ferramenta certa para o Sudoku.** O Min-Conflicts
   resolveu só 64% e é a abordagem mais lenta: as restrições do Sudoku são
   apertadas demais para consertar a grade por trocas locais.
5. **A dificuldade real está na estrutura do puzzle, não no número de
   pistas.** Os puzzles do Kaggle com poucas pistas são triviais para qualquer
   busca com inferência; os do `top95` e do `hardest` separam as abordagens.
6. **A referência confirma a direção.** O OR-Tools resolve tudo quase sem
   busca, graças à propagação forte. O caminho para melhorar os solvers do
   projeto é o mesmo: propagar mais, com um custo por passo menor.
