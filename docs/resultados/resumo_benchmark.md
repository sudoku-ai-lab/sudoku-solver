# Resumo numérico do benchmark

Total de execuções analisadas: **1991**.

## Por algoritmo (geral)

| Algoritmo | Resolvidos | Sem solução | Timeout | Erro | Taxa de sucesso | Mediana tempo (ms) | Q1–Q3 (ms) | Mediana nós | Mediana retrocessos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `backtracking` | 158/181 | 0 | 23 | 0 | 87.3% | 16.99 | 2.60–101.07 | 1796 | 1741 |
| `forward-checking` | 168/181 | 0 | 13 | 0 | 92.8% | 2.73 | 0.95–12.95 | 622 | 572 |
| `forward-checking-lcv` | 163/181 | 0 | 18 | 0 | 90.1% | 3.89 | 1.01–18.25 | 487 | 436 |
| `forward-checking-mrv` | 180/181 | 0 | 1 | 0 | 99.4% | 0.96 | 0.52–2.65 | 63 | 13 |
| `forward-checking-mrv-lcv` | 177/181 | 0 | 4 | 0 | 97.8% | 1.13 | 0.64–2.51 | 59 | 7 |
| `ac3` | 173/181 | 0 | 8 | 0 | 95.6% | 5.53 | 3.52–9.97 | 54 | 2 |
| `ac3-lcv` | 168/181 | 0 | 13 | 0 | 92.8% | 5.09 | 3.58–8.82 | 53 | 1 |
| `ac3-mrv` | 174/181 | 0 | 7 | 0 | 96.1% | 5.22 | 3.59–9.59 | 53 | 1 |
| `ac3-mrv-lcv` | 172/181 | 0 | 9 | 0 | 95.0% | 5.56 | 3.75–8.86 | 53 | 1 |
| `min-conflicts` | 116/181 | 0 | 65 | 0 | 64.1% | 157.16 | 53.28–458.36 | 1512 | 0 |
| `ortools` | 181/181 | 0 | 0 | 0 | 100.0% | 3.64 | 2.58–6.08 | 0 | 0 |

## Por conjunto e dificuldade

| Conjunto | Dificuldade | Algoritmo | Resolvidos | Timeout | Mediana tempo (ms) | Mediana nós | Mediana retrocessos |
|---|---|---|---:|---:|---:|---:|---:|
| `easy50` | `easy` | `backtracking` | 48/50 | 2 | 33.95 | 3572 | 3518 |
| `easy50` | `easy` | `forward-checking` | 50/50 | 0 | 5.33 | 1062 | 1009 |
| `easy50` | `easy` | `forward-checking-lcv` | 50/50 | 0 | 8.67 | 1230 | 1176 |
| `easy50` | `easy` | `forward-checking-mrv` | 50/50 | 0 | 0.98 | 73 | 20 |
| `easy50` | `easy` | `forward-checking-mrv-lcv` | 50/50 | 0 | 1.23 | 80 | 27 |
| `easy50` | `easy` | `ac3` | 50/50 | 0 | 5.00 | 58 | 6 |
| `easy50` | `easy` | `ac3-lcv` | 50/50 | 0 | 4.65 | 59 | 6 |
| `easy50` | `easy` | `ac3-mrv` | 50/50 | 0 | 4.68 | 56 | 2 |
| `easy50` | `easy` | `ac3-mrv-lcv` | 50/50 | 0 | 5.37 | 57 | 4 |
| `easy50` | `easy` | `min-conflicts` | 33/50 | 17 | 296.02 | 3314 | 0 |
| `easy50` | `easy` | `ortools` | 50/50 | 0 | 3.02 | 0 | 0 |
| `kaggle-sample` | `easy` | `backtracking` | 30/30 | 0 | 1.66 | 101 | 60 |
| `kaggle-sample` | `easy` | `forward-checking` | 30/30 | 0 | 0.59 | 66 | 25 |
| `kaggle-sample` | `easy` | `forward-checking-lcv` | 30/30 | 0 | 0.81 | 52 | 13 |
| `kaggle-sample` | `easy` | `forward-checking-mrv` | 30/30 | 0 | 0.52 | 40 | 0 |
| `kaggle-sample` | `easy` | `forward-checking-mrv-lcv` | 30/30 | 0 | 0.62 | 40 | 0 |
| `kaggle-sample` | `easy` | `ac3` | 30/30 | 0 | 3.64 | 40 | 0 |
| `kaggle-sample` | `easy` | `ac3-lcv` | 30/30 | 0 | 3.46 | 40 | 0 |
| `kaggle-sample` | `easy` | `ac3-mrv` | 30/30 | 0 | 3.94 | 40 | 0 |
| `kaggle-sample` | `easy` | `ac3-mrv-lcv` | 30/30 | 0 | 3.57 | 40 | 0 |
| `kaggle-sample` | `easy` | `min-conflicts` | 29/30 | 1 | 36.51 | 251 | 0 |
| `kaggle-sample` | `easy` | `ortools` | 30/30 | 0 | 2.72 | 0 | 0 |
| `kaggle-sample` | `medium` | `backtracking` | 30/30 | 0 | 3.75 | 442 | 395 |
| `kaggle-sample` | `medium` | `forward-checking` | 30/30 | 0 | 1.03 | 160 | 113 |
| `kaggle-sample` | `medium` | `forward-checking-lcv` | 30/30 | 0 | 1.48 | 141 | 93 |
| `kaggle-sample` | `medium` | `forward-checking-mrv` | 30/30 | 0 | 0.59 | 48 | 0 |
| `kaggle-sample` | `medium` | `forward-checking-mrv-lcv` | 30/30 | 0 | 0.65 | 47 | 0 |
| `kaggle-sample` | `medium` | `ac3` | 30/30 | 0 | 4.07 | 48 | 0 |
| `kaggle-sample` | `medium` | `ac3-lcv` | 30/30 | 0 | 5.01 | 47 | 0 |
| `kaggle-sample` | `medium` | `ac3-mrv` | 30/30 | 0 | 4.06 | 47 | 0 |
| `kaggle-sample` | `medium` | `ac3-mrv-lcv` | 30/30 | 0 | 4.41 | 47 | 0 |
| `kaggle-sample` | `medium` | `min-conflicts` | 27/30 | 3 | 149.02 | 1255 | 0 |
| `kaggle-sample` | `medium` | `ortools` | 30/30 | 0 | 2.58 | 0 | 0 |
| `kaggle-sample` | `hard` | `backtracking` | 30/30 | 0 | 62.16 | 5764 | 5710 |
| `kaggle-sample` | `hard` | `forward-checking` | 30/30 | 0 | 5.20 | 1450 | 1398 |
| `kaggle-sample` | `hard` | `forward-checking-lcv` | 30/30 | 0 | 5.25 | 764 | 712 |
| `kaggle-sample` | `hard` | `forward-checking-mrv` | 30/30 | 0 | 0.80 | 66 | 14 |
| `kaggle-sample` | `hard` | `forward-checking-mrv-lcv` | 30/30 | 0 | 0.97 | 66 | 14 |
| `kaggle-sample` | `hard` | `ac3` | 30/30 | 0 | 4.43 | 60 | 8 |
| `kaggle-sample` | `hard` | `ac3-lcv` | 30/30 | 0 | 4.03 | 53 | 1 |
| `kaggle-sample` | `hard` | `ac3-mrv` | 30/30 | 0 | 4.04 | 54 | 1 |
| `kaggle-sample` | `hard` | `ac3-mrv-lcv` | 30/30 | 0 | 4.22 | 54 | 1 |
| `kaggle-sample` | `hard` | `min-conflicts` | 23/30 | 7 | 332.70 | 3947 | 0 |
| `kaggle-sample` | `hard` | `ortools` | 30/30 | 0 | 2.78 | 0 | 0 |
| `top95` | `hard` | `backtracking` | 11/30 | 19 | 675.27 | 89343 | 89279 |
| `top95` | `hard` | `forward-checking` | 17/30 | 13 | 309.54 | 68692 | 68628 |
| `top95` | `hard` | `forward-checking-lcv` | 12/30 | 18 | 85.01 | 13810 | 13750 |
| `top95` | `hard` | `forward-checking-mrv` | 29/30 | 1 | 29.16 | 3726 | 3662 |
| `top95` | `hard` | `forward-checking-mrv-lcv` | 26/30 | 4 | 55.83 | 4864 | 4802 |
| `top95` | `hard` | `ac3` | 22/30 | 8 | 248.43 | 3232 | 3172 |
| `top95` | `hard` | `ac3-lcv` | 17/30 | 13 | 170.79 | 1511 | 1447 |
| `top95` | `hard` | `ac3-mrv` | 23/30 | 7 | 60.07 | 983 | 925 |
| `top95` | `hard` | `ac3-mrv-lcv` | 21/30 | 9 | 80.50 | 1557 | 1499 |
| `top95` | `hard` | `min-conflicts` | 1/30 | 29 | 198.53 | 2509 | 0 |
| `top95` | `hard` | `ortools` | 30/30 | 0 | 8.17 | 0 | 0 |
| `hardest` | `very-hard` | `backtracking` | 9/11 | 2 | 101.43 | 10179 | 10126 |
| `hardest` | `very-hard` | `forward-checking` | 11/11 | 0 | 39.18 | 7840 | 7781 |
| `hardest` | `very-hard` | `forward-checking-lcv` | 11/11 | 0 | 55.41 | 5466 | 5407 |
| `hardest` | `very-hard` | `forward-checking-mrv` | 11/11 | 0 | 2.91 | 217 | 159 |
| `hardest` | `very-hard` | `forward-checking-mrv-lcv` | 11/11 | 0 | 2.02 | 174 | 117 |
| `hardest` | `very-hard` | `ac3` | 11/11 | 0 | 22.94 | 223 | 168 |
| `hardest` | `very-hard` | `ac3-lcv` | 11/11 | 0 | 7.49 | 96 | 43 |
| `hardest` | `very-hard` | `ac3-mrv` | 11/11 | 0 | 9.70 | 90 | 37 |
| `hardest` | `very-hard` | `ac3-mrv-lcv` | 11/11 | 0 | 6.07 | 83 | 26 |
| `hardest` | `very-hard` | `min-conflicts` | 3/11 | 8 | 1099.58 | 11712 | 0 |
| `hardest` | `very-hard` | `ortools` | 11/11 | 0 | 5.99 | 0 | 0 |
