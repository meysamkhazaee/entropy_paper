# RQ5 on dev (in-sample for LFP): where LFP works and fails (post hoc, descriptive, uncorrected)

76 bugs. Per-bug CC F1 (a bug without CC tests counts 1 if nothing is predicted, else 0) and rank of the first faulty line.

## By failing

| failing   |   bugs |   F1 LFP |   F1 LFP-noname |   F1 LFP spectra only |   F1 Bayes multi |   F1 FPCC |   F1 TriCoCo |   F1 all passing | LFP vs TriCoCo +/-   | median rank LFP / Ochiai   |   LFP Top-10 |
|:----------|-------:|---------:|----------------:|----------------------:|-----------------:|----------:|-------------:|-----------------:|:---------------------|:---------------------------|-------------:|
| 1         |     51 |    0.631 |           0.566 |                 0.543 |            0.463 |     0.476 |        0.371 |            0.324 | 28/7                 | 10.0 / 15.0                |         0.51 |
| 2-3       |     19 |    0.699 |           0.613 |                 0.577 |            0.497 |     0.509 |        0.464 |            0.346 | 11/2                 | 10.0 / 41.0                |         0.53 |
| 4-10      |      4 |    0.847 |           0.864 |                 0.866 |            0.616 |     0.55  |        0.362 |            0.42  | 2/1                  | 10.5 / 50.0                |         0.5  |
| >10       |      2 |    0.51  |           0.51  |                 0.51  |            0.51  |     0.934 |        0.5   |            0.996 | 1/0                  | 44.0 / 138.8               |         0.5  |

## By cc

| cc     |   bugs |   F1 LFP |   F1 LFP-noname |   F1 LFP spectra only |   F1 Bayes multi |   F1 FPCC |   F1 TriCoCo |   F1 all passing | LFP vs TriCoCo +/-   | median rank LFP / Ochiai   |   LFP Top-10 |
|:-------|-------:|---------:|----------------:|----------------------:|-----------------:|----------:|-------------:|-----------------:|:---------------------|:---------------------------|-------------:|
| 0      |      8 |    0.5   |           0.375 |                 0.25  |            0.375 |     0.25  |        0.5   |            0.125 | 0/0                  | 1.8 / 2.8                  |         0.88 |
| 1-10   |     28 |    0.736 |           0.617 |                 0.593 |            0.572 |     0.629 |        0.603 |            0.279 | 11/8                 | 4.2 / 7.8                  |         0.75 |
| 11-100 |     22 |    0.696 |           0.603 |                 0.621 |            0.592 |     0.46  |        0.307 |            0.347 | 16/1                 | 12.8 / 34.8                |         0.41 |
| >100   |     18 |    0.554 |           0.637 |                 0.603 |            0.252 |     0.459 |        0.155 |            0.574 | 15/1                 | 90.5 / 190.5               |         0.11 |

## By cc_share

| cc_share     |   bugs |   F1 LFP |   F1 LFP-noname |   F1 LFP spectra only |   F1 Bayes multi |   F1 FPCC |   F1 TriCoCo |   F1 all passing | LFP vs TriCoCo +/-   | median rank LFP / Ochiai   |   LFP Top-10 |
|:-------------|-------:|---------:|----------------:|----------------------:|-----------------:|----------:|-------------:|-----------------:|:---------------------|:---------------------------|-------------:|
| 0            |      8 |    0.5   |           0.375 |                 0.25  |            0.375 |     0.25  |        0.5   |            0.125 | 0/0                  | 1.8 / 2.8                  |         0.88 |
| (0, 0.25]    |     35 |    0.647 |           0.534 |                 0.532 |            0.478 |     0.514 |        0.537 |            0.087 | 14/9                 | 4.5 / 7.5                  |         0.6  |
| (0.25, 0.75] |     26 |    0.673 |           0.673 |                 0.649 |            0.465 |     0.521 |        0.247 |            0.62  | 21/1                 | 21.5 / 79.8                |         0.31 |
| (0.75, 1]    |      7 |    0.821 |           0.828 |                 0.803 |            0.679 |     0.637 |        0.165 |            0.949 | 7/0                  | 16.5 / 80.0                |         0.43 |

## By passing

| passing   |   bugs |   F1 LFP |   F1 LFP-noname |   F1 LFP spectra only |   F1 Bayes multi |   F1 FPCC |   F1 TriCoCo |   F1 all passing | LFP vs TriCoCo +/-   | median rank LFP / Ochiai   |   LFP Top-10 |
|:----------|-------:|---------:|----------------:|----------------------:|-----------------:|----------:|-------------:|-----------------:|:---------------------|:---------------------------|-------------:|
| <=30      |     16 |    0.796 |           0.715 |                 0.747 |            0.61  |     0.724 |        0.505 |            0.587 | 9/4                  | 6.0 / 21.2                 |         0.69 |
| 31-300    |     20 |    0.696 |           0.596 |                 0.53  |            0.503 |     0.519 |        0.539 |            0.316 | 8/2                  | 9.5 / 11.2                 |         0.5  |
| >300      |     39 |    0.57  |           0.528 |                 0.502 |            0.404 |     0.385 |        0.262 |            0.258 | 25/4                 | 12.0 / 24.0                |         0.44 |

## By fault_lines

| fault_lines   |   bugs |   F1 LFP |   F1 LFP-noname |   F1 LFP spectra only |   F1 Bayes multi |   F1 FPCC |   F1 TriCoCo |   F1 all passing | LFP vs TriCoCo +/-   | median rank LFP / Ochiai   |   LFP Top-10 |
|:--------------|-------:|---------:|----------------:|----------------------:|-----------------:|----------:|-------------:|-----------------:|:---------------------|:---------------------------|-------------:|
| 1             |     31 |    0.572 |           0.532 |                 0.523 |            0.457 |     0.482 |        0.345 |            0.357 | 18/4                 | 8.0 / 20.0                 |         0.55 |
| 2-5           |     35 |    0.74  |           0.645 |                 0.649 |            0.54  |     0.506 |        0.477 |            0.314 | 18/6                 | 11.0 / 24.0                |         0.49 |
| >5            |     10 |    0.626 |           0.592 |                 0.421 |            0.35  |     0.534 |        0.293 |            0.47  | 6/0                  | 8.5 / 8.5                  |         0.5  |

## By project

| project   |   LFP |   LFP-noname |   TriCoCo |   FPCC |   bugs |
|:----------|------:|-------------:|----------:|-------:|-------:|
| Chart     | 0.757 |        0.754 |     0.789 |  0.869 |      5 |
| Closure   | 0.468 |        0.492 |     0.141 |  0.346 |     26 |
| Lang      | 0.883 |        0.759 |     0.753 |  0.794 |     12 |
| Math      | 0.793 |        0.642 |     0.422 |  0.507 |     20 |
| Mockito   | 0.572 |        0.442 |     0.418 |  0.451 |      8 |
| Time      | 0.584 |        0.586 |     0.31  |  0.276 |      5 |

## Spearman correlation with LFP's per-bug F1 (bugs with CC tests)

| trait       |    rho |     p |
|:------------|-------:|------:|
| failing     |  0.011 | 0.93  |
| passing     | -0.254 | 0.036 |
| cc          | -0.249 | 0.041 |
| cc_share    |  0.065 | 0.6   |
| candidates  | -0.402 | 0.001 |
| fault_lines | -0.019 | 0.88  |
| fault_mass  |  0.353 | 0.003 |
| top_mass    |  0.105 | 0.395 |

## CC F1 when the fault is or is not among LFP's top 10 lines (bugs with CC tests)

| fault in LFP top 10   |   bugs |   mean_F1 |   median_fault_mass |
|:----------------------|-------:|----------:|--------------------:|
| False                 |     36 |     0.582 |               0.011 |
| True                  |     32 |     0.78  |               0.094 |

## Bugs without CC tests (8): share where nothing is predicted (F1 = 1)

|   LFP |   LFP-noname |   Bayes multi |   FPCC |   TriCoCo |
|------:|-------------:|--------------:|-------:|----------:|
|   0.5 |        0.375 |         0.375 |   0.25 |       0.5 |

## LFP errors (FP + FN) behind pooled F1: the 10 largest bugs hold 83% of all errors; 3 bugs hold half

| bug         |   tp |   fp |   fn | project   |   cc |   passing |   predicted |   errors |
|:------------|-----:|-----:|-----:|:----------|-----:|----------:|------------:|---------:|
| Closure-65  |    0 | 2102 |    0 | Closure   |    0 |      3731 |        2102 |     2102 |
| Closure-66  |  165 |    2 | 1936 | Closure   | 2101 |      5983 |         167 |     1938 |
| Closure-38  | 1661 | 1731 |    1 | Closure   | 1662 |      4006 |        3392 |     1732 |
| Closure-95  | 1418 |    0 |  716 | Closure   | 2134 |      2283 |        1418 |      716 |
| Closure-112 |   82 |  591 |   16 | Closure   |   98 |      3220 |         673 |      607 |
| Mockito-24  |    4 |  564 |    0 | Mockito   |    4 |      1048 |         568 |      564 |
| Closure-17  |    4 |  412 |   24 | Closure   |   28 |      6538 |         416 |      436 |
| Mockito-13  |   62 |  121 |  218 | Mockito   |  280 |       738 |         183 |      339 |
| Closure-68  | 2072 |    0 |  324 | Closure   | 2396 |      4608 |        2072 |      324 |
| Closure-108 |    8 |    0 |  257 | Closure   |  265 |       451 |           8 |      257 |

## Bugs with CC tests where LFP's F1 < 0.2: 12 of 68

fault not a candidate point (omission or uncovered): 1; fault outside top 10: 8; nothing predicted: 0; median CC share 0.05 vs 0.22 over all bugs with CC tests; median passing tests 750 vs 318; projects: {'Closure': 6, 'Math': 2, 'Mockito': 2, 'Chart': 1, 'Time': 1}
