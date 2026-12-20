# LFP on Defects4J v1.2 test

302 bugs, 302 with a rankable fault.

| method           |   CC F1 per bug |   CC F1 pooled |   P pooled |   R pooled |     MFR |   median |   Top1 |   Top3 |   Top5 |   Top10 |
|:-----------------|----------------:|---------------:|-----------:|-----------:|--------:|---------:|-------:|-------:|-------:|--------:|
| LFP              |           0.557 |          0.497 |      0.594 |      0.427 | 138.523 |     9    |     36 |     91 |    123 |     160 |
| LFP-noname       |           0.499 |          0.474 |      0.479 |      0.47  | 160.391 |    12.5  |     47 |     95 |    115 |     144 |
| LFP spectra only |           0.494 |          0.462 |      0.503 |      0.426 | 177.848 |    16.25 |     30 |     81 |    100 |     132 |
| EVANS            |           0.165 |          0.097 |      0.549 |      0.053 | nan     |   nan    |    nan |    nan |    nan |     nan |
| EVANS-dev        |           0.299 |          0.341 |      0.216 |      0.811 | nan     |   nan    |    nan |    nan |    nan |     nan |
| FPCC-F1          |           0.453 |          0.353 |      0.454 |      0.289 | nan     |   nan    |    nan |    nan |    nan |     nan |
| FPCC-FL          |           0.342 |          0.052 |      0.25  |      0.029 | nan     |   nan    |    nan |    nan |    nan |     nan |
| TriCoCo          |           0.357 |          0.135 |      0.733 |      0.074 | nan     |   nan    |    nan |    nan |    nan |     nan |
| TriCoCo-dev      |           0.353 |          0.176 |      0.504 |      0.106 | nan     |   nan    |    nan |    nan |    nan |     nan |
| all_pass         |           0.299 |          0.328 |      0.196 |      1     | nan     |   nan    |    nan |    nan |    nan |     nan |
| core_all         |           0.242 |          0.088 |      0.46  |      0.049 | nan     |   nan    |    nan |    nan |    nan |     nan |
| cov_sim          |           0.387 |          0.389 |      0.254 |      0.829 | nan     |   nan    |    nan |    nan |    nan |     nan |
| tech1            |           0.352 |          0.351 |      0.214 |      0.963 | nan     |   nan    |    nan |    nan |    nan |     nan |
| tech2            |           0.371 |          0.407 |      0.279 |      0.753 | nan     |   nan    |    nan |    nan |    nan |     nan |
| ochiai           |         nan     |        nan     |    nan     |    nan     | 195.041 |    19    |     13 |     62 |     90 |     124 |
| dstar2           |         nan     |        nan     |    nan     |    nan     | 194.781 |    19    |     14 |     63 |     91 |     124 |

Per-bug CC F1 by project

| method           |   Chart |   Closure |   Lang |   Math |   Mockito |   Time |
|:-----------------|--------:|----------:|-------:|-------:|----------:|-------:|
| LFP              |   0.692 |     0.465 |  0.671 |  0.606 |     0.509 |  0.484 |
| LFP-noname       |   0.482 |     0.401 |  0.644 |  0.55  |     0.513 |  0.443 |
| LFP spectra only |   0.54  |     0.395 |  0.641 |  0.542 |     0.485 |  0.419 |
| FPCC-F1          |   0.461 |     0.37  |  0.55  |  0.5   |     0.478 |  0.411 |
| TriCoCo          |   0.475 |     0.205 |  0.516 |  0.414 |     0.358 |  0.395 |
| EVANS            |   0.286 |     0.089 |  0.233 |  0.251 |     0.05  |  0.078 |
| all_pass         |   0.179 |     0.307 |  0.225 |  0.383 |     0.37  |  0.113 |

## Frozen hypotheses: LFP (Wilcoxon over bugs, log rank, Holm over the six)

| metric   | a          | b       |   n |   mean_a |   mean_b |   better |   worse |      p | rank_ratio           |   p_holm |
|:---------|:-----------|:--------|----:|---------:|---------:|---------:|--------:|-------:|:---------------------|---------:|
| F1       | LFP        | FPCC-F1 | 302 |   0.5568 |   0.4535 |      154 |      63 | 0      |                      |   0      |
| F1       | LFP        | TriCoCo | 302 |   0.5568 |   0.3571 |      170 |      56 | 0      |                      |   0      |
| rank     | LFP        | ochiai  | 302 | 138.523  | 195.041  |      202 |      64 | 0      | 0.542 [0.477, 0.615] |   0      |
| F1       | LFP-noname | FPCC-F1 | 302 |   0.4994 |   0.4535 |      124 |      93 | 0.0083 |                      |   0.0083 |
| F1       | LFP-noname | TriCoCo | 302 |   0.4994 |   0.3571 |      156 |      72 | 0      |                      |   0      |
| rank     | LFP-noname | ochiai  | 302 | 160.391  | 195.041  |      191 |      91 | 0      | 0.652 [0.579, 0.732] |   0      |

## Sensitivity: the 1 bugs without LFP input count as 'no CC predicted' and as the Ochiai rank: Mockito-15

| metric   | a          | b       |   n |   mean_a |   mean_b |   better |   worse |      p | rank_ratio           |   p_holm |
|:---------|:-----------|:--------|----:|---------:|---------:|---------:|--------:|-------:|:---------------------|---------:|
| F1       | LFP        | FPCC-F1 | 303 |   0.555  |   0.452  |      154 |      63 | 0      |                      |   0      |
| F1       | LFP        | TriCoCo | 303 |   0.555  |   0.3559 |      170 |      56 | 0      |                      |   0      |
| rank     | LFP        | ochiai  | 303 | 139.12   | 195.452  |      202 |      64 | 0      | 0.544 [0.478, 0.616] |   0      |
| F1       | LFP-noname | FPCC-F1 | 303 |   0.4977 |   0.452  |      124 |      93 | 0.0083 |                      |   0.0083 |
| F1       | LFP-noname | TriCoCo | 303 |   0.4977 |   0.3559 |      156 |      72 | 0      |                      |   0      |
| rank     | LFP-noname | ochiai  | 303 | 160.916  | 195.452  |      191 |      91 | 0      | 0.653 [0.580, 0.732] |   0      |

## Averaged like the papers: F1 from averaged P and R per project

| method            |   Chart |   Closure |   Lang |   Math |   Mockito |   Time |   mean |
|:------------------|--------:|----------:|-------:|-------:|----------:|-------:|-------:|
| LFP               |    74.1 |      63.9 |   72.7 |   68.2 |      65.8 |   57.4 |   67   |
| LFP-noname        |    56.8 |      59.5 |   68.4 |   61.6 |      66.5 |   55.3 |   61.4 |
| LFP spectra only  |    61.9 |      58.1 |   68   |   61.6 |      64.3 |   51.7 |   60.9 |
| all_pass          |    23.1 |      37.3 |   26.3 |   45.9 |      45.2 |   12.9 |   31.8 |
| core_all          |    35.3 |       9.9 |   50.2 |   42.8 |      30.1 |    2   |   28.4 |
| tech1             |    26.4 |      39.6 |   49.1 |   50.3 |      54.2 |   15.6 |   39.2 |
| tech2             |    32.6 |      47   |   51.7 |   52.9 |      53.8 |   21.1 |   43.2 |
| cov_sim           |    42.3 |      46.6 |   52.6 |   57.2 |      47.4 |   21   |   44.5 |
| FPCC-F1           |    57.1 |      55.6 |   62.6 |   58.1 |      62.9 |   54.5 |   58.4 |
| FPCC-FL           |    48.3 |      37.1 |   46.4 |   45.7 |      44.5 |   40.7 |   43.8 |
| TriCoCo           |    58.7 |      32.9 |   57.9 |   49.2 |      45.5 |   51.5 |   49.3 |
| EVANS             |    32.5 |      12.4 |   24.9 |   26.8 |       8.5 |   14.3 |   19.9 |
| TriCoCo-dev       |    55.8 |      44.6 |   58   |   44.7 |      51.6 |   50.7 |   50.9 |
| EVANS-dev         |    21.2 |      39.4 |   28.7 |   46.2 |      43   |   14.1 |   32.1 |
| TriCoCo PUBLISHED |    71   |      48   |   64   |   46   |      44   |   58   |   55.2 |
| EVANS PUBLISHED   |    71   |      68   |   67   |   75   |      76   |   52   |   68.2 |
