# Transformer trace LM pilot, Siemens tcas,schedule (50 versions, steps=400)

## CC ranking (mean over versions)

| signal | AUC | R@P98 |
|---|---|---|
| TLM-LLR | 0.719 | 0.629 |
| TLM-CEfail | 0.728 | 0.638 |
| ngram-LLR n=2 | 0.711 | 0.779 |
| FPCC p | 0.994 | 0.946 |

## FL, line level, tie-averaged first faulty rank

| method | MFR | Top-1 | Top-5 | Top-10 |
|---|---|---|---|---|
| TLM-surprisal | 10.40 | 3 | 14 | 28 |
| ochiai | 7.06 | 5 | 22 | 36 |
| dstar2 | 7.02 | 6 | 22 | 36 |

mean seconds per version: 117.6
