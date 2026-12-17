# Generative fault posteriors, frozen on dev, on fresh

171 bugs, 165 with a rankable fault. tau chosen on dev: {'single': 0.1, 'single classes': 0.05, 'multi': 0.05}. Largest difference of a test's CC probability between two seeds: median over bugs 0.018, above 0.1 in 0 bugs.

| method                 |   CC F1 per bug |   CC F1 pooled |     MFR |   median |   Top1 |   Top3 |   Top5 |   Top10 |
|:-----------------------|----------------:|---------------:|--------:|---------:|-------:|-------:|-------:|--------:|
| LFP                    |           0.512 |          0.359 | 118.782 |     12.5 |     27 |     49 |     57 |      77 |
| LFP-noname             |           0.527 |          0.411 | 127.352 |     15   |     34 |     50 |     60 |      77 |
| LFP spectra only       |           0.52  |          0.381 | 138.436 |     15.5 |     26 |     45 |     55 |      72 |
| single                 |           0.414 |          0.276 | 153.209 |     17.5 |     21 |     45 |     56 |      68 |
| single tau 0.5         |           0.341 |          0.109 | 153.209 |     17.5 |     21 |     45 |     56 |      68 |
| single classes         |           0.415 |          0.297 | 153.909 |     18.5 |     22 |     47 |     55 |      70 |
| single classes tau 0.5 |           0.327 |          0.079 | 153.909 |     18.5 |     22 |     47 |     55 |      70 |
| multi                  |           0.438 |          0.214 | 146.497 |     18.5 |     21 |     44 |     57 |      70 |
| multi tau 0.5          |           0.28  |          0.039 | 146.497 |     18.5 |     21 |     44 |     57 |      70 |
| TriCoCo                |           0.342 |        nan     | nan     |    nan   |    nan |    nan |    nan |     nan |
| FPCC                   |           0.439 |        nan     | nan     |    nan   |    nan |    nan |    nan |     nan |
| Ochiai                 |         nan     |        nan     | 155.67  |     17.5 |     19 |     40 |     51 |      64 |

## Secondary hypotheses (addendum 5; Wilcoxon, log rank for FL, Holm over the eleven)

| metric     | a                | b             |   n |   mean_a |   mean_b |   better |   worse |      p | ratio                |   p_holm |
|:-----------|:-----------------|:--------------|----:|---------:|---------:|---------:|--------:|-------:|:---------------------|---------:|
| per-bug F1 | LFP              | multi         | 171 |   0.512  |   0.4382 |       90 |      46 | 0.0046 |                      |   0.0139 |
| per-bug F1 | LFP              | multi tau 0.5 | 171 |   0.512  |   0.2803 |      123 |      30 | 0      |                      |   0      |
| per-bug F1 | LFP              | single        | 171 |   0.512  |   0.4136 |       89 |      48 | 0.001  |                      |   0.0051 |
| per-bug F1 | LFP-noname       | multi         | 171 |   0.5268 |   0.4382 |       90 |      42 | 0.0005 |                      |   0.0038 |
| per-bug F1 | LFP spectra only | multi         | 171 |   0.52   |   0.4382 |       90 |      44 | 0.0009 |                      |   0.0051 |
| per-bug F1 | LFP spectra only | single        | 171 |   0.52   |   0.4136 |       88 |      45 | 0.0002 |                      |   0.0018 |
| per-bug F1 | multi            | TriCoCo       | 168 |   0.433  |   0.342  |       81 |      58 | 0.0076 |                      |   0.0152 |
| rank       | LFP              | single        | 165 | 118.782  | 153.209  |       84 |      42 | 0.0001 | 0.781 [0.678, 0.892] |   0.0007 |
| rank       | LFP-noname       | single        | 165 | 127.352  | 153.209  |       90 |      48 | 0      | 0.763 [0.662, 0.869] |   0.0005 |
| rank       | LFP spectra only | single        | 165 | 138.436  | 153.209  |       80 |      45 | 0.0025 | 0.877 [0.791, 0.969] |   0.01   |
| rank       | LFP spectra only | multi         | 165 | 138.436  | 146.497  |       77 |      48 | 0.0113 | 0.882 [0.773, 1.003] |   0.0152 |
