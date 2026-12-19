# RQ3: one posterior or two steps, frozen on dev, on fresh

tau of route A: {'LFP|relabel|ochiai': 2.0, 'LFP|clean|ochiai': 0.75, 'LFP|relabel|dstar2': 2.0, 'LFP|clean|dstar2': 0.75, 'LFP-noname|relabel|ochiai': 2.0, 'LFP-noname|clean|ochiai': 0.75, 'LFP-noname|relabel|dstar2': 2.0, 'LFP-noname|clean|dstar2': 0.75, 'FPCC|relabel|ochiai': 2.0, 'FPCC|clean|ochiai': 0.8, 'FPCC|relabel|dstar2': 2.0, 'FPCC|clean|dstar2': 0.85, 'TriCoCo|relabel|ochiai': 2.0, 'TriCoCo|clean|ochiai': 2.0, 'TriCoCo|relabel|dstar2': 2.0, 'TriCoCo|clean|dstar2': 2.0} (2.0 = never treat)

| method                          |   n |     MFR |   median |   gmean |   Top1 |   Top3 |   Top5 |   Top10 |
|:--------------------------------|----:|--------:|---------:|--------:|-------:|-------:|-------:|--------:|
| LFP direct                      | 165 | 118.782 |    12.5  |  14.729 |     27 |     49 |     57 |      77 |
| LFP-noname direct               | 165 | 127.352 |    15    |  14.404 |     34 |     50 |     60 |      77 |
| spectra direct                  | 165 | 138.436 |    15.5  |  16.543 |     26 |     45 |     55 |      72 |
| ochiai raw                      | 165 | 155.67  |    17.5  |  20.208 |     19 |     40 |     51 |      64 |
| oracle > relabel > ochiai       | 165 |  20.194 |     4.5  |   5.539 |     27 |     63 |     90 |     116 |
| oracle > clean > ochiai         | 165 |  99.339 |    10    |  13.614 |     17 |     36 |     53 |      84 |
| LFP > relabel > ochiai          | 165 | 155.67  |    17.5  |  20.208 |     19 |     40 |     51 |      64 |
| LFP > clean > ochiai            | 165 | 157.936 |    17    |  19.744 |     16 |     42 |     53 |      72 |
| LFP > soft > ochiai             | 165 | 154.706 |    18.5  |  18.808 |     23 |     45 |     55 |      68 |
| LFP-noname > relabel > ochiai   | 165 | 155.67  |    17.5  |  20.208 |     19 |     40 |     51 |      64 |
| LFP-noname > clean > ochiai     | 165 | 157.994 |    17.5  |  19.475 |     15 |     47 |     54 |      70 |
| LFP-noname > soft > ochiai      | 165 | 156.209 |    18.5  |  18.691 |     24 |     47 |     55 |      69 |
| FPCC > relabel > ochiai         | 165 | 155.67  |    17.5  |  20.208 |     19 |     40 |     51 |      64 |
| FPCC > clean > ochiai           | 165 | 167.812 |    17.5  |  19.849 |     20 |     44 |     54 |      68 |
| FPCC > soft > ochiai            | 165 | 164.327 |    19    |  19.205 |     23 |     46 |     57 |      69 |
| TriCoCo > relabel > ochiai      | 162 | 154.58  |    17.5  |  19.721 |     19 |     40 |     51 |      63 |
| TriCoCo > clean > ochiai        | 162 | 154.58  |    17.5  |  19.721 |     19 |     40 |     51 |      63 |
| TriCoCo > soft > ochiai         | 162 | 169.315 |    17.25 |  19.686 |     20 |     46 |     54 |      66 |
| dstar2 raw                      | 165 | 153.127 |    17.5  |  19.59  |     20 |     42 |     51 |      66 |
| oracle > relabel > dstar2       | 165 |  21.221 |     4.5  |   5.628 |     27 |     63 |     90 |     115 |
| oracle > clean > dstar2         | 165 | 100.058 |    10.5  |  14.028 |     17 |     36 |     53 |      82 |
| LFP > relabel > dstar2          | 165 | 153.127 |    17.5  |  19.59  |     20 |     42 |     51 |      66 |
| LFP > clean > dstar2            | 165 | 157.045 |    17    |  19.589 |     16 |     42 |     53 |      74 |
| LFP > soft > dstar2             | 165 | 150.658 |    19    |  18.139 |     24 |     47 |     59 |      69 |
| LFP-noname > relabel > dstar2   | 165 | 153.127 |    17.5  |  19.59  |     20 |     42 |     51 |      66 |
| LFP-noname > clean > dstar2     | 165 | 157.2   |    17    |  19.131 |     16 |     47 |     54 |      72 |
| LFP-noname > soft > dstar2      | 165 | 152.064 |    19    |  18.369 |     23 |     49 |     58 |      68 |
| FPCC > relabel > dstar2         | 165 | 153.127 |    17.5  |  19.59  |     20 |     42 |     51 |      66 |
| FPCC > clean > dstar2           | 165 | 164.736 |    17.5  |  19.283 |     22 |     45 |     55 |      71 |
| FPCC > soft > dstar2            | 165 | 164.618 |    19    |  19.285 |     23 |     46 |     57 |      69 |
| TriCoCo > relabel > dstar2      | 162 | 153.978 |    17.5  |  19.242 |     20 |     42 |     51 |      65 |
| TriCoCo > clean > dstar2        | 162 | 153.978 |    17.5  |  19.242 |     20 |     42 |     51 |      65 |
| TriCoCo > soft > dstar2         | 162 | 169.802 |    17.75 |  19.737 |     20 |     47 |     55 |      65 |
| LFP > oracle-clean              | 165 |  72.5   |     6.5  |   8.22  |     29 |     55 |     77 |     100 |
| LFP > oracle-relabel            | 165 |  47.248 |     3.5  |   5.123 |     38 |     79 |     98 |     118 |
| LFP > clean@0.35 > learned      | 165 | 151.921 |    20    |  24.159 |     11 |     21 |     37 |      57 |
| LFP > clean@0.5 > learned       | 165 | 134.518 |    15.5  |  19.501 |     14 |     33 |     49 |      70 |
| LFP > clean@0.7 > learned       | 165 | 115.491 |    12.5  |  15.172 |     18 |     46 |     60 |      78 |
| LFP > clean@0.9 > learned       | 165 | 121.297 |    12.5  |  14.703 |     25 |     49 |     58 |      78 |
| LFP > soft > learned            | 165 | 117.855 |    12.5  |  14.652 |     27 |     49 |     60 |      77 |
| LFP > relabel@0.5 > learned     | 165 | 129.736 |    19    |  19.183 |     20 |     37 |     50 |      68 |
| LFP > relabel@0.7 > learned     | 165 | 112.152 |    18    |  16.459 |     18 |     43 |     56 |      72 |
| LFP > relabel@0.9 > learned     | 165 | 151.918 |    12.5  |  15.951 |     25 |     47 |     57 |      76 |
| spectra > oracle-clean          | 165 |  98.645 |     7    |   9.388 |     27 |     51 |     74 |      95 |
| spectra > oracle-relabel        | 165 |  47.736 |     3.5  |   5.05  |     37 |     79 |    100 |     120 |
| spectra > clean@0.35 > learned  | 165 | 161.264 |    22    |  24.705 |      9 |     22 |     41 |      61 |
| spectra > clean@0.5 > learned   | 165 | 141.8   |    15.5  |  20.134 |     11 |     33 |     49 |      68 |
| spectra > clean@0.7 > learned   | 165 | 140.048 |    15.5  |  17.157 |     18 |     44 |     59 |      75 |
| spectra > clean@0.9 > learned   | 165 | 153.555 |    13.5  |  16.585 |     26 |     44 |     56 |      75 |
| spectra > soft > learned        | 165 | 136.361 |    14    |  15.7   |     27 |     48 |     57 |      75 |
| spectra > relabel@0.5 > learned | 165 | 150.115 |    22    |  20.706 |     16 |     41 |     52 |      68 |
| spectra > relabel@0.7 > learned | 165 | 156.897 |    22    |  21.523 |     14 |     35 |     52 |      67 |
| spectra > relabel@0.9 > learned | 165 | 168.879 |    15.5  |  17.028 |     26 |     43 |     55 |      73 |

## Secondary hypotheses (addendum 6; Wilcoxon on log rank, Holm over the ten)

ratio: geometric mean of rank(direct) / rank(two steps), below 1 = direct better, with 95 % bootstrap interval; margin [0.80, 1.25]

| route   | direct            | two_steps                       |   n |   direct_better |   direct_worse |   ratio |     lo |     hi | equivalent   | gain_excluded   |      p |   p_holm |
|:--------|:------------------|:--------------------------------|----:|----------------:|---------------:|--------:|-------:|-------:|:-------------|:----------------|-------:|---------:|
| A       | LFP direct        | LFP > clean > dstar2            | 165 |              90 |             43 |  0.7519 | 0.6492 | 0.8635 | no           | yes             | 0      |   0.0001 |
| A       | LFP direct        | LFP > soft > dstar2             | 165 |              76 |             48 |  0.812  | 0.7022 | 0.9335 | no           | yes             | 0.0008 |   0.0054 |
| A       | LFP-noname direct | LFP-noname > clean > dstar2     | 165 |              95 |             46 |  0.7529 | 0.6522 | 0.8608 | no           | yes             | 0      |   0.0002 |
| A       | LFP-noname direct | LFP-noname > soft > dstar2      | 165 |              86 |             50 |  0.7841 | 0.6773 | 0.9003 | no           | yes             | 0.0004 |   0.0034 |
| B       | LFP direct        | LFP > clean@0.9 > learned       | 165 |              26 |             25 |  1.0018 | 0.9723 | 1.0328 | yes          | yes             | 0.944  |   1      |
| B       | LFP direct        | LFP > soft > learned            | 165 |              34 |             36 |  1.0052 | 0.9618 | 1.0481 | yes          | yes             | 0.5065 |   1      |
| B       | LFP direct        | LFP > relabel@0.9 > learned     | 165 |              44 |             42 |  0.9234 | 0.8194 | 1.0247 | yes          | yes             | 0.7631 |   1      |
| B       | spectra direct    | spectra > clean@0.9 > learned   | 165 |              20 |             29 |  0.9975 | 0.9697 | 1.0211 | yes          | yes             | 0.6544 |   1      |
| B       | spectra direct    | spectra > soft > learned        | 165 |              31 |             50 |  1.0537 | 1.0047 | 1.1105 | yes          | yes             | 0.0087 |   0.0524 |
| B       | spectra direct    | spectra > relabel@0.9 > learned | 165 |              37 |             47 |  0.9715 | 0.8967 | 1.0427 | yes          | yes             | 0.3653 |   1      |

## The same without Closure

| route   | direct            | two_steps                       |   n |   direct_better |   direct_worse |   ratio |     lo |     hi | equivalent   | gain_excluded   |      p |   p_holm |
|:--------|:------------------|:--------------------------------|----:|----------------:|---------------:|--------:|-------:|-------:|:-------------|:----------------|-------:|---------:|
| A       | LFP direct        | LFP > clean > dstar2            | 131 |              65 |             37 |  0.8057 | 0.7159 | 0.9039 | no           | yes             | 0.0003 |   0.0033 |
| A       | LFP direct        | LFP > soft > dstar2             | 131 |              54 |             40 |  0.8595 | 0.7616 | 0.9682 | no           | yes             | 0.0099 |   0.0792 |
| A       | LFP-noname direct | LFP-noname > clean > dstar2     | 131 |              70 |             38 |  0.8084 | 0.7031 | 0.9151 | no           | yes             | 0.0008 |   0.0071 |
| A       | LFP-noname direct | LFP-noname > soft > dstar2      | 131 |              61 |             42 |  0.8528 | 0.7407 | 0.9665 | no           | yes             | 0.0167 |   0.1168 |
| B       | LFP direct        | LFP > clean@0.9 > learned       | 131 |              21 |             17 |  1.0094 | 0.9744 | 1.0466 | yes          | yes             | 0.9191 |   1      |
| B       | LFP direct        | LFP > soft > learned            | 131 |              22 |             27 |  1.0172 | 0.9854 | 1.0498 | yes          | yes             | 0.2425 |   1      |
| B       | LFP direct        | LFP > relabel@0.9 > learned     | 131 |              35 |             29 |  0.9398 | 0.8215 | 1.0527 | yes          | yes             | 0.6662 |   1      |
| B       | spectra direct    | spectra > clean@0.9 > learned   | 131 |              15 |             17 |  1.0061 | 0.9899 | 1.0267 | yes          | yes             | 0.9553 |   1      |
| B       | spectra direct    | spectra > soft > learned        | 131 |              23 |             36 |  1.0371 | 1.0024 | 1.0766 | yes          | yes             | 0.0607 |   0.3642 |
| B       | spectra direct    | spectra > relabel@0.9 > learned | 131 |              30 |             29 |  0.9651 | 0.8788 | 1.0451 | yes          | yes             | 0.9278 |   1      |
