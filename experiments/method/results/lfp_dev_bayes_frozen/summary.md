# Generative fault posteriors, frozen on dev, on dev (in-sample)

76 bugs, 76 with a rankable fault. tau chosen on dev: {'single': 0.1, 'single classes': 0.05, 'multi': 0.05}. Largest difference of a test's CC probability between two seeds: median over bugs 0.018, above 0.1 in 0 bugs.

| method                 |   CC F1 per bug |   CC F1 pooled |     MFR |   median |   Top1 |   Top3 |   Top5 |   Top10 |
|:-----------------------|----------------:|---------------:|--------:|---------:|-------:|-------:|-------:|--------:|
| LFP                    |           0.656 |          0.592 |  62.158 |    10    |     13 |     25 |     31 |      39 |
| LFP-noname             |           0.592 |          0.612 |  83.618 |     7    |     12 |     28 |     36 |      42 |
| LFP spectra only       |           0.567 |          0.697 |  74.888 |    11    |     11 |     23 |     28 |      37 |
| single                 |           0.475 |          0.512 | 114.789 |    20.5  |      4 |     17 |     21 |      33 |
| single tau 0.5         |           0.394 |          0.133 | 114.789 |    20.5  |      4 |     17 |     21 |      33 |
| single classes         |           0.492 |          0.483 | 128.329 |    20.25 |      5 |     17 |     23 |      33 |
| single classes tau 0.5 |           0.357 |          0.058 | 128.329 |    20.25 |      5 |     17 |     23 |      33 |
| multi                  |           0.481 |          0.255 | 181.296 |    21.25 |      5 |     16 |     22 |      31 |
| multi tau 0.5          |           0.321 |          0.013 | 181.296 |    21.25 |      5 |     16 |     22 |      31 |
| TriCoCo                |           0.398 |        nan     | nan     |   nan    |    nan |    nan |    nan |     nan |
| FPCC                   |           0.5   |        nan     | nan     |   nan    |    nan |    nan |    nan |     nan |
| Ochiai                 |         nan     |        nan     | 118.717 |    21    |      4 |     17 |     21 |      32 |

## Secondary hypotheses (addendum 5; Wilcoxon, log rank for FL, Holm over the eleven)

| metric     | a                | b             |   n |   mean_a |   mean_b |   better |   worse |      p | ratio                |   p_holm |
|:-----------|:-----------------|:--------------|----:|---------:|---------:|---------:|--------:|-------:|:---------------------|---------:|
| per-bug F1 | LFP              | multi         |  76 |   0.6565 |   0.4811 |       40 |      15 | 0.0003 |                      |   0.0019 |
| per-bug F1 | LFP              | multi tau 0.5 |  76 |   0.6565 |   0.3212 |       51 |      11 | 0      |                      |   0.0002 |
| per-bug F1 | LFP              | single        |  76 |   0.6565 |   0.4746 |       40 |      13 | 0.0004 |                      |   0.0021 |
| per-bug F1 | LFP-noname       | multi         |  76 |   0.5919 |   0.4811 |       41 |      14 | 0.0074 |                      |   0.0297 |
| per-bug F1 | LFP spectra only | multi         |  76 |   0.5675 |   0.4811 |       35 |      19 | 0.031  |                      |   0.093  |
| per-bug F1 | LFP spectra only | single        |  76 |   0.5675 |   0.4746 |       37 |      18 | 0.0377 |                      |   0.093  |
| per-bug F1 | multi            | TriCoCo       |  75 |   0.4769 |   0.3977 |       40 |      20 | 0.0836 |                      |   0.093  |
| rank       | LFP              | single        |  76 |  62.1579 | 114.79   |       51 |      11 | 0      | 0.511 [0.399, 0.648] |   0      |
| rank       | LFP-noname       | single        |  76 |  83.6184 | 114.79   |       48 |      19 | 0      | 0.561 [0.449, 0.685] |   0      |
| rank       | LFP spectra only | single        |  76 |  74.8882 | 114.79   |       44 |      16 | 0      | 0.635 [0.521, 0.758] |   0      |
| rank       | LFP spectra only | multi         |  76 |  74.8882 | 181.296  |       46 |      16 | 0      | 0.583 [0.456, 0.729] |   0.0001 |
