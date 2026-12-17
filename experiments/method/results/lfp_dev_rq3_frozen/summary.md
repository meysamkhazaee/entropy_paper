# RQ3: one posterior or two steps, frozen on dev, on dev (in-sample)

tau of route A: {'LFP|relabel|ochiai': 2.0, 'LFP|clean|ochiai': 0.75, 'LFP|relabel|dstar2': 2.0, 'LFP|clean|dstar2': 0.75, 'LFP-noname|relabel|ochiai': 2.0, 'LFP-noname|clean|ochiai': 0.75, 'LFP-noname|relabel|dstar2': 2.0, 'LFP-noname|clean|dstar2': 0.75, 'FPCC|relabel|ochiai': 2.0, 'FPCC|clean|ochiai': 0.8, 'FPCC|relabel|dstar2': 2.0, 'FPCC|clean|dstar2': 0.85, 'TriCoCo|relabel|ochiai': 2.0, 'TriCoCo|clean|ochiai': 2.0, 'TriCoCo|relabel|dstar2': 2.0, 'TriCoCo|clean|dstar2': 2.0} (2.0 = never treat)

| method                          |   n |     MFR |   median |   gmean |   Top1 |   Top3 |   Top5 |   Top10 |
|:--------------------------------|----:|--------:|---------:|--------:|-------:|-------:|-------:|--------:|
| LFP direct                      |  76 |  62.158 |    10    |  10.239 |     13 |     25 |     31 |      39 |
| LFP-noname direct               |  76 |  83.618 |     7    |  11.225 |     12 |     28 |     36 |      42 |
| spectra direct                  |  76 |  74.888 |    11    |  12.708 |     11 |     23 |     28 |      37 |
| ochiai raw                      |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| oracle > relabel > ochiai       |  76 |  11.046 |     3.5  |   4.576 |     10 |     35 |     45 |      56 |
| oracle > clean > ochiai         |  76 |  41.559 |    11.25 |  10.995 |      3 |     21 |     27 |      37 |
| LFP > relabel > ochiai          |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| LFP > clean > ochiai            |  76 | 114.934 |    18    |  20.207 |      4 |     17 |     21 |      34 |
| LFP > soft > ochiai             |  76 | 115.513 |    18    |  19.966 |      5 |     17 |     22 |      33 |
| LFP-noname > relabel > ochiai   |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| LFP-noname > clean > ochiai     |  76 | 116.796 |    20.5  |  21.144 |      4 |     16 |     21 |      33 |
| LFP-noname > soft > ochiai      |  76 | 114.961 |    20.5  |  21.199 |      4 |     15 |     21 |      32 |
| FPCC > relabel > ochiai         |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| FPCC > clean > ochiai           |  76 | 116.875 |    18    |  20.024 |      5 |     17 |     21 |      34 |
| FPCC > soft > ochiai            |  76 | 115.02  |    18    |  20.204 |      4 |     15 |     21 |      34 |
| TriCoCo > relabel > ochiai      |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| TriCoCo > clean > ochiai        |  76 | 118.717 |    21    |  21.559 |      4 |     17 |     21 |      32 |
| TriCoCo > soft > ochiai         |  76 | 123.145 |    23.25 |  24.648 |      4 |     14 |     19 |      28 |
| dstar2 raw                      |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| oracle > relabel > dstar2       |  76 |  11.046 |     3.5  |   4.576 |     10 |     35 |     45 |      56 |
| oracle > clean > dstar2         |  76 |  41.559 |    11.25 |  10.995 |      3 |     21 |     27 |      37 |
| LFP > relabel > dstar2          |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| LFP > clean > dstar2            |  76 | 111.697 |    18    |  19.83  |      4 |     17 |     21 |      34 |
| LFP > soft > dstar2             |  76 | 114.039 |    14.75 |  19.199 |      5 |     17 |     22 |      34 |
| LFP-noname > relabel > dstar2   |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| LFP-noname > clean > dstar2     |  76 | 113.533 |    20.5  |  20.744 |      4 |     16 |     21 |      33 |
| LFP-noname > soft > dstar2      |  76 | 112.816 |    15.5  |  20.063 |      4 |     15 |     21 |      33 |
| FPCC > relabel > dstar2         |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| FPCC > clean > dstar2           |  76 | 113.487 |    18    |  19.62  |      5 |     17 |     21 |      34 |
| FPCC > soft > dstar2            |  76 | 114.783 |    18    |  19.682 |      5 |     16 |     22 |      34 |
| TriCoCo > relabel > dstar2      |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| TriCoCo > clean > dstar2        |  76 | 115.276 |    21    |  21.12  |      4 |     17 |     21 |      32 |
| TriCoCo > soft > dstar2         |  76 | 119.395 |    21.75 |  23.721 |      4 |     14 |     19 |      29 |
| LFP > oracle-clean              |  76 |  24.507 |     3.75 |   5.267 |     14 |     35 |     42 |      51 |
| LFP > oracle-relabel            |  76 |  15.678 |     2    |   2.983 |     20 |     46 |     56 |      67 |
| LFP > clean@0.35 > learned      |  76 |  73.296 |     9.5  |  12.897 |      6 |     20 |     27 |      39 |
| LFP > clean@0.5 > learned       |  76 |  65.263 |     8    |  11.585 |      8 |     21 |     28 |      40 |
| LFP > clean@0.7 > learned       |  76 |  61.691 |    11.25 |  11.472 |      7 |     23 |     29 |      37 |
| LFP > clean@0.9 > learned       |  76 |  61.566 |    10    |  10.201 |     12 |     25 |     31 |      38 |
| LFP > soft > learned            |  76 |  61.658 |     8.5  |  10.288 |     12 |     24 |     31 |      39 |
| LFP > relabel@0.5 > learned     |  76 |  79.507 |    10    |  13.261 |      9 |     21 |     26 |      38 |
| LFP > relabel@0.7 > learned     |  76 |  74.632 |     8.75 |  13.312 |      7 |     22 |     28 |      39 |
| LFP > relabel@0.9 > learned     |  76 |  60.526 |     9.75 |  10.763 |     11 |     24 |     30 |      39 |
| spectra > oracle-clean          |  76 |  29.329 |     4.25 |   6.13  |     11 |     34 |     40 |      49 |
| spectra > oracle-relabel        |  76 |  17.309 |     2.25 |   3.445 |     20 |     43 |     54 |      61 |
| spectra > clean@0.35 > learned  |  76 |  75.033 |    17    |  16.921 |      6 |     16 |     22 |      32 |
| spectra > clean@0.5 > learned   |  76 |  74.388 |    14    |  15.147 |      7 |     18 |     23 |      33 |
| spectra > clean@0.7 > learned   |  76 |  74.921 |    12.5  |  13.773 |     11 |     22 |     27 |      37 |
| spectra > clean@0.9 > learned   |  76 |  75.408 |    11.75 |  13.316 |     10 |     21 |     28 |      37 |
| spectra > soft > learned        |  76 |  72.151 |    10    |  13.075 |      8 |     20 |     28 |      38 |
| spectra > relabel@0.5 > learned |  76 |  88.013 |    16.5  |  17.584 |      7 |     20 |     23 |      31 |
| spectra > relabel@0.7 > learned |  76 |  96.638 |    14.5  |  17.777 |      9 |     20 |     23 |      35 |
| spectra > relabel@0.9 > learned |  76 |  78.546 |     9    |  13.144 |     11 |     23 |     28 |      39 |

## Secondary hypotheses (addendum 6; Wilcoxon on log rank, Holm over the ten)

ratio: geometric mean of rank(direct) / rank(two steps), below 1 = direct better, with 95 % bootstrap interval; margin [0.80, 1.25]

| route   | direct            | two_steps                       |   n |   direct_better |   direct_worse |   ratio |     lo |     hi | equivalent   | gain_excluded   |      p |   p_holm |
|:--------|:------------------|:--------------------------------|----:|----------------:|---------------:|--------:|-------:|-------:|:-------------|:----------------|-------:|---------:|
| A       | LFP direct        | LFP > clean > dstar2            |  76 |              52 |             10 |  0.5163 | 0.4032 | 0.6466 | no           | yes             | 0      |   0      |
| A       | LFP direct        | LFP > soft > dstar2             |  76 |              51 |             11 |  0.5333 | 0.4182 | 0.6636 | no           | yes             | 0      |   0      |
| A       | LFP-noname direct | LFP-noname > clean > dstar2     |  76 |              50 |             17 |  0.5411 | 0.4321 | 0.6645 | no           | yes             | 0      |   0      |
| A       | LFP-noname direct | LFP-noname > soft > dstar2      |  76 |              49 |             17 |  0.5595 | 0.4595 | 0.674  | no           | yes             | 0      |   0      |
| B       | LFP direct        | LFP > clean@0.9 > learned       |  76 |               9 |              9 |  1.0037 | 0.9565 | 1.0478 | yes          | yes             | 0.6165 |   1      |
| B       | LFP direct        | LFP > soft > learned            |  76 |              16 |             14 |  0.9952 | 0.9373 | 1.054  | yes          | yes             | 0.9263 |   1      |
| B       | LFP direct        | LFP > relabel@0.9 > learned     |  76 |              19 |             13 |  0.9513 | 0.8314 | 1.0459 | yes          | yes             | 0.6808 |   1      |
| B       | spectra direct    | spectra > clean@0.9 > learned   |  76 |              12 |             10 |  0.9543 | 0.8784 | 1.0115 | yes          | yes             | 0.5481 |   1      |
| B       | spectra direct    | spectra > soft > learned        |  76 |              14 |             20 |  0.9719 | 0.9005 | 1.032  | yes          | yes             | 0.2891 |   1      |
| B       | spectra direct    | spectra > relabel@0.9 > learned |  76 |              19 |             12 |  0.9668 | 0.9096 | 1.0225 | yes          | yes             | 0.147  |   0.8821 |
