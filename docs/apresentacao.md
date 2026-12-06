# Roteiro da apresentação

Sequência sugerida de slides, com a mensagem principal de cada um e o material
que a sustenta. Todos os números saem da rodada oficial em
[resultados/](resultados/); os detalhes estão em
[metodologia.md](metodologia.md) e
[analise_experimentos.md](analise_experimentos.md).

## 1. Título

**IMD3001 — Sudoku como CSP: comparando algoritmos de busca**

Equipe: Hélio Filho, Matheus Henrique, Rafael Fernandes e Tobias Lopes.

## 2. O problema

**Mensagem:** o objetivo não é só resolver Sudoku, é comparar de forma justa
e reprodutível como cada técnica de CSP se comporta.

- Pergunta: quanto cada técnica (inferência, heurísticas, busca local) reduz o
  trabalho e o tempo, e em que tipo de puzzle?
- Métricas: taxa de sucesso, tempo, nós expandidos e retrocessos, por
  dificuldade.

## 3. Modelagem

**Mensagem:** o Sudoku é um CSP com 81 variáveis, domínio de 1 a 9 e 27
restrições "todos diferentes".

- Cada casa tem 20 vizinhos.
- Pistas têm domínio de um só valor; os outros domínios começam completos,
  para medir o efeito de cada técnica.
- Toda resposta passa por um validador independente.

Material: uma grade com uma casa destacada e seus 20 vizinhos.

## 4. Técnicas comparadas

**Mensagem:** 9 configurações de busca, uma busca local e uma referência
externa.

- Inferência: nenhuma (backtracking), Forward Checking ou AC-3.
- Heurísticas: MRV (casa mais apertada) e LCV (valor mais folgado).
- Min-Conflicts: começa com a grade cheia e conserta por trocas.
- OR-Tools CP-SAT: referência em C++, fora do ranking do projeto.

Material: tabela da seção 2 de `metodologia.md`.

## 5. Como medimos

**Mensagem:** todos os algoritmos rodam nos mesmos puzzles, nas mesmas
condições, e a rodada pode ser repetida.

- 181 puzzles: `easy50`, 90 do Kaggle (30 por faixa), 30 do `top95` e os 11 do
  `hardest`.
- Processo separado, aquecimento, limite de 2 s, validação de toda resposta.
- CSV e registro da rodada versionados; um comando repete tudo em ~10 minutos.

## 6. Taxa de sucesso

**Mensagem:** Forward Checking com MRV resolve 99,4%, a um puzzle do OR-Tools;
Min-Conflicts resolve só 64%.

Material: `resultados/02_taxa_sucesso.png`.

## 7. Tempo

**Mensagem:** Forward Checking com MRV é o mais rápido (mediana de 0,96 ms),
mais rápido até que o OR-Tools (3,64 ms) nos puzzles fáceis.

Material: `resultados/01_tempo_execucao.png`. Lembrar que a mediana só conta
execuções resolvidas.

## 8. Menos nós não é menos tempo

**Mensagem:** o AC-3 faz metade dos nós do Forward Checking com MRV, mas leva
quase 4 vezes mais tempo.

Material: `resultados/03_metricas_busca_csp.png` e a tabela dos 158 puzzles
comuns (seção 4 da análise). Nós e retrocessos só se comparam entre as 9
configurações de busca.

## 9. Dificuldade

**Mensagem:** número de pistas é um indicador fraco; o `top95` separa as
abordagens, o Kaggle não.

Material: `resultados/04_desempenho_por_dificuldade.png`. Exemplo: o
backtracking precisa de 5.764 nós no Kaggle "hard" e de 89.343 no `top95`.

## 10. Limitações

**Mensagem:** cada técnica tem um custo, e o experimento tem limites.

- Algoritmos: explosão do backtracking, custo por nó do AC-3, LCV que não se
  paga, mínimos locais do Min-Conflicts.
- Experimento: uma repetição, uma máquina, limite de 2 s, amostra do `top95`,
  Python contra C++.

Material: `resultados/05_limitacoes_e_tradeoffs.png`.

## 11. Conclusões

1. Inferência + MRV é o que mais importa: Forward Checking com MRV é a melhor
   abordagem do projeto.
2. Menos nós não é menos tempo: o AC-3 perde pelo custo da propagação.
3. MRV ajuda sempre; LCV não compensa no Sudoku.
4. Busca local não serve bem para restrições tão apertadas.
5. A dificuldade está na estrutura do puzzle, não no número de pistas.

## 12. Perguntas

Link do repositório e comando para reproduzir:

```bash
python experiments/run_suite.py --timeout 2.0 --top95-limit 30 --kaggle-per-level 30
```
