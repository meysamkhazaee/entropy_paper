# LFP on Defects4J v1.2 dev (in-sample)

76 bugs, 76 with a rankable fault.

| method         |   CC F1 per bug |   CC F1 pooled |   P pooled |   R pooled |     MFR |   median |   Top1 |   Top3 |   Top5 |   Top10 |
|:---------------|----------------:|---------------:|-----------:|-----------:|--------:|---------:|-------:|-------:|-------:|--------:|
| LFP            |           0.656 |          0.592 |      0.556 |      0.633 |  62.158 |       10 |     13 |     25 |     31 |      39 |
| LFP-noname     |           0.592 |          0.612 |      0.506 |      0.774 |  83.618 |        7 |     12 |     28 |     36 |      42 |
| EVANS          |           0.144 |          0.005 |      0.32  |      0.003 | nan     |      nan |    nan |    nan |    nan |     nan |
| FPCC-F1        |           0.5   |          0.47  |      0.589 |      0.392 | nan     |      nan |    nan |    nan |    nan |     nan |
| FPCC-FL        |           0.405 |          0.083 |      0.577 |      0.045 | nan     |      nan |    nan |    nan |    nan |     nan |
| TriCoCo        |           0.392 |          0.121 |      0.538 |      0.068 | nan     |      nan |    nan |    nan |    nan |     nan |
| all_pass       |           0.353 |          0.231 |      0.13  |      1     | nan     |      nan |    nan |    nan |    nan |     nan |
| core_all       |           0.247 |          0.05  |      0.447 |      0.026 | nan     |      nan |    nan |    nan |    nan |     nan |
| cov_sim        |           0.471 |          0.293 |      0.172 |      0.972 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.0      |           0.347 |          0.241 |      0.141 |      0.832 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.0001   |           0.229 |          0.171 |      0.357 |      0.112 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.001    |           0.189 |          0.031 |      0.477 |      0.016 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.003    |           0.173 |          0.024 |      0.505 |      0.013 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.01     |           0.17  |          0.022 |      0.506 |      0.011 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.03     |           0.163 |          0.019 |      0.55  |      0.01  | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.05     |           0.16  |          0.017 |      0.527 |      0.008 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.1      |           0.158 |          0.015 |      0.503 |      0.007 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.2      |           0.148 |          0.007 |      0.365 |      0.004 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.3      |           0.144 |          0.006 |      0.325 |      0.003 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.4      |           0.144 |          0.006 |      0.33  |      0.003 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.5      |           0.144 |          0.005 |      0.32  |      0.003 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.6      |           0.143 |          0.004 |      0.301 |      0.002 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.7      |           0.143 |          0.004 |      0.293 |      0.002 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.8      |           0.143 |          0.004 |      0.306 |      0.002 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.9      |           0.129 |          0.002 |      0.312 |      0.001 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.95     |           0.114 |          0.001 |      0.273 |      0.001 | nan     |      nan |    nan |    nan |    nan |     nan |
| evans@0.99     |           0.106 |          0.001 |      0.571 |      0     | nan     |      nan |    nan |    nan |    nan |     nan |
| tech1          |           0.42  |          0.25  |      0.143 |      0.998 | nan     |      nan |    nan |    nan |    nan |     nan |
| tech2          |           0.466 |          0.325 |      0.201 |      0.845 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.0    |           0.412 |          0.169 |      0.339 |      0.112 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.0001 |           0.412 |          0.169 |      0.339 |      0.112 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.001  |           0.412 |          0.169 |      0.34  |      0.112 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.003  |           0.413 |          0.169 |      0.345 |      0.112 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.01   |           0.414 |          0.168 |      0.355 |      0.11  | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.03   |           0.415 |          0.163 |      0.373 |      0.104 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.05   |           0.416 |          0.16  |      0.382 |      0.101 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.1    |           0.406 |          0.151 |      0.386 |      0.094 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.2    |           0.391 |          0.136 |      0.398 |      0.082 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.3    |           0.394 |          0.125 |      0.395 |      0.074 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.4    |           0.414 |          0.121 |      0.405 |      0.071 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.5    |           0.391 |          0.118 |      0.532 |      0.066 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.6    |           0.385 |          0.112 |      0.529 |      0.063 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.7    |           0.387 |          0.108 |      0.534 |      0.06  | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.8    |           0.375 |          0.101 |      0.535 |      0.056 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.9    |           0.295 |          0.083 |      0.494 |      0.045 | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.95   |           0.244 |          0.074 |      0.483 |      0.04  | nan     |      nan |    nan |    nan |    nan |     nan |
| tricoco@0.99   |           0.177 |          0.016 |      0.211 |      0.008 | nan     |      nan |    nan |    nan |    nan |     nan |
| ochiai         |         nan     |        nan     |    nan     |    nan     | 118.717 |       21 |      4 |     17 |     21 |      32 |
| dstar2         |         nan     |        nan     |    nan     |    nan     | 115.276 |       21 |      4 |     17 |     21 |      32 |

Per-bug CC F1 by project

| method     |   Chart |   Closure |   Lang |   Math |   Mockito |   Time |
|:-----------|--------:|----------:|-------:|-------:|----------:|-------:|
| LFP        |   0.757 |     0.468 |  0.883 |  0.793 |     0.572 |  0.584 |
| LFP-noname |   0.754 |     0.492 |  0.759 |  0.642 |     0.442 |  0.586 |
| FPCC-F1    |   0.869 |     0.346 |  0.794 |  0.507 |     0.451 |  0.276 |
| TriCoCo    |   0.789 |     0.136 |  0.753 |  0.422 |     0.418 |  0.31  |
| EVANS      |   0.133 |     0.115 |  0.314 |  0.171 |     0.01  |  0     |
| all_pass   |   0.418 |     0.313 |  0.233 |  0.532 |     0.375 |  0.027 |

## Frozen hypotheses: LFP (Wilcoxon over bugs, log rank, Holm over the six)

| metric   | a          | b       |   n |   mean_a |   mean_b |   better |   worse |      p | rank_ratio           |   p_holm |
|:---------|:-----------|:--------|----:|---------:|---------:|---------:|--------:|-------:|:---------------------|---------:|
| F1       | LFP        | FPCC-F1 |  76 |   0.6565 |   0.4999 |       41 |      14 | 0.0005 |                      |   0.0015 |
| F1       | LFP        | TriCoCo |  76 |   0.6565 |   0.3924 |       43 |      10 | 0      |                      |   0      |
| rank     | LFP        | ochiai  |  76 |  62.1579 | 118.717  |       52 |      11 | 0      | 0.475 [0.360, 0.614] |   0      |
| F1       | LFP-noname | FPCC-F1 |  76 |   0.5919 |   0.4999 |       38 |      18 | 0.0205 |                      |   0.0205 |
| F1       | LFP-noname | TriCoCo |  76 |   0.5919 |   0.3924 |       43 |      14 | 0.0005 |                      |   0.0015 |
| rank     | LFP-noname | ochiai  |  76 |  83.6184 | 118.717  |       51 |      16 | 0      | 0.521 [0.409, 0.646] |   0      |
