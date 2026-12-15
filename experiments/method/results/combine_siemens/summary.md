# EFL + FPCC combination and soft weighting, Siemens (127 versions, dev)

## CC detection (micro over passing tests)

| method | P | R | F1 | MCC | F1 macro |
|---|---|---|---|---|---|
| all_pass | 0.524 | 1.000 | 0.688 | 0.000 | 0.708 |
| core_all | 1.000 | 0.387 | 0.558 | 0.481 | 0.501 |
| EFL | 0.825 | 0.680 | 0.746 | 0.526 | 0.720 |
| EFL-vote>=0.5 | 0.825 | 0.540 | 0.653 | 0.436 | 0.658 |
| EFL-vote>=0.8 | 0.838 | 0.523 | 0.644 | 0.438 | 0.649 |
| FPCC | 0.737 | 0.853 | 0.791 | 0.529 | 0.795 |
| EFL AND FPCC | 0.839 | 0.678 | 0.750 | 0.540 | 0.724 |
| EFL OR FPCC | 0.729 | 0.855 | 0.787 | 0.518 | 0.791 |
| mean(EFL,FPCC) | 0.843 | 0.606 | 0.705 | 0.497 | 0.695 |
| oracle (ceiling) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

## FL, dstar2, line level, tie-averaged first faulty rank

original: MFR 9.31, Top-1 24, Top-5 64, Top-10 90

| method | treatment | MFR | Top-1 | Top-5 | Top-10 | better/worse | p (Wilcoxon) |
|---|---|---|---|---|---|---|---|
| all_pass | relabel | 39.79 | 3 | 20 | 45 | 35/91 | 3.1e-11 |
| all_pass | clean | 16.77 | 0 | 7 | 55 | 37/88 | 4.11e-08 |
| core_all | relabel | 8.15 | 27 | 72 | 95 | 42/16 | 0.0121 |
| core_all | clean | 9.08 | 26 | 68 | 87 | 20/20 | 0.666 |
| EFL | relabel | 19.33 | 7 | 46 | 68 | 55/59 | 0.0103 |
| EFL | clean | 10.55 | 14 | 62 | 83 | 34/49 | 0.0887 |
| EFL | soft | 10.63 | 14 | 62 | 84 | 28/47 | 0.0151 |
| EFL | srelabel | 18.43 | 10 | 52 | 70 | 53/52 | 0.0227 |
| EFL-vote>=0.5 | relabel | 18.89 | 9 | 52 | 68 | 54/52 | 0.0149 |
| EFL-vote>=0.5 | clean | 10.70 | 12 | 62 | 84 | 27/51 | 0.00711 |
| EFL-vote>=0.5 | soft | 10.63 | 14 | 62 | 84 | 28/47 | 0.0151 |
| EFL-vote>=0.5 | srelabel | 18.43 | 10 | 52 | 70 | 53/52 | 0.0227 |
| EFL-vote>=0.8 | relabel | 18.40 | 10 | 52 | 67 | 51/53 | 0.00775 |
| EFL-vote>=0.8 | clean | 10.66 | 14 | 62 | 84 | 28/47 | 0.014 |
| EFL-vote>=0.8 | soft | 10.63 | 14 | 62 | 84 | 28/47 | 0.0151 |
| EFL-vote>=0.8 | srelabel | 18.43 | 10 | 52 | 70 | 53/52 | 0.0227 |
| FPCC | relabel | 26.89 | 1 | 35 | 54 | 53/71 | 2.48e-05 |
| FPCC | clean | 9.43 | 2 | 70 | 90 | 48/58 | 0.458 |
| FPCC | soft | 8.91 | 27 | 70 | 89 | 27/24 | 0.588 |
| FPCC | srelabel | 25.87 | 2 | 38 | 62 | 55/68 | 0.000949 |
| EFL AND FPCC | relabel | 17.69 | 7 | 48 | 70 | 57/57 | 0.022 |
| EFL AND FPCC | clean | 10.18 | 14 | 66 | 88 | 39/44 | 0.429 |
| EFL AND FPCC | soft | 9.81 | 24 | 66 | 84 | 19/29 | 0.0889 |
| EFL AND FPCC | srelabel | 14.29 | 12 | 57 | 84 | 55/39 | 0.944 |
| EFL OR FPCC | relabel | 28.55 | 1 | 35 | 52 | 52/72 | 1.2e-05 |
| EFL OR FPCC | clean | 9.87 | 2 | 67 | 85 | 44/62 | 0.155 |
| EFL OR FPCC | soft | 9.66 | 18 | 65 | 89 | 39/39 | 0.815 |
| EFL OR FPCC | srelabel | 28.45 | 4 | 35 | 59 | 53/68 | 3.73e-05 |
| mean(EFL,FPCC) | relabel | 16.96 | 13 | 53 | 72 | 57/50 | 0.124 |
| mean(EFL,FPCC) | clean | 10.06 | 16 | 63 | 88 | 36/45 | 0.37 |
| mean(EFL,FPCC) | soft | 9.90 | 24 | 65 | 85 | 21/26 | 0.241 |
| mean(EFL,FPCC) | srelabel | 22.43 | 8 | 38 | 60 | 56/62 | 0.000642 |
| oracle (ceiling) | relabel | 3.04 | 28 | 119 | 125 | 85/14 | 1.62e-14 |
| oracle (ceiling) | clean | 5.04 | 14 | 79 | 117 | 81/21 | 4.8e-11 |

## FL, ochiai, line level, tie-averaged first faulty rank

original: MFR 9.49, Top-1 23, Top-5 64, Top-10 90

| method | treatment | MFR | Top-1 | Top-5 | Top-10 | better/worse | p (Wilcoxon) |
|---|---|---|---|---|---|---|---|
| all_pass | relabel | 39.79 | 3 | 20 | 45 | 35/91 | 4e-11 |
| all_pass | clean | 16.77 | 0 | 7 | 55 | 39/85 | 1.07e-07 |
| core_all | relabel | 8.41 | 27 | 72 | 91 | 35/21 | 0.0768 |
| core_all | clean | 9.26 | 26 | 67 | 87 | 21/22 | 0.748 |
| EFL | relabel | 17.49 | 10 | 48 | 68 | 52/57 | 0.00856 |
| EFL | clean | 10.97 | 14 | 62 | 82 | 34/56 | 0.0122 |
| EFL | soft | 11.01 | 14 | 61 | 84 | 28/50 | 0.00558 |
| EFL | srelabel | 17.84 | 10 | 52 | 67 | 49/53 | 0.00745 |
| EFL-vote>=0.5 | relabel | 17.85 | 9 | 53 | 67 | 49/55 | 0.00529 |
| EFL-vote>=0.5 | clean | 11.07 | 12 | 62 | 84 | 27/54 | 0.00311 |
| EFL-vote>=0.5 | soft | 11.01 | 14 | 61 | 84 | 28/50 | 0.00558 |
| EFL-vote>=0.5 | srelabel | 17.84 | 10 | 52 | 67 | 49/53 | 0.00745 |
| EFL-vote>=0.8 | relabel | 17.52 | 10 | 52 | 66 | 46/54 | 0.00315 |
| EFL-vote>=0.8 | clean | 10.97 | 14 | 61 | 85 | 29/49 | 0.0103 |
| EFL-vote>=0.8 | soft | 11.01 | 14 | 61 | 84 | 28/50 | 0.00558 |
| EFL-vote>=0.8 | srelabel | 17.84 | 10 | 52 | 67 | 49/53 | 0.00745 |
| FPCC | relabel | 25.16 | 4 | 38 | 53 | 51/69 | 2.33e-05 |
| FPCC | clean | 10.01 | 2 | 70 | 89 | 47/66 | 0.0988 |
| FPCC | soft | 9.15 | 27 | 70 | 89 | 29/27 | 0.724 |
| FPCC | srelabel | 19.61 | 6 | 44 | 66 | 57/57 | 0.0308 |
| EFL AND FPCC | relabel | 16.03 | 10 | 50 | 72 | 53/56 | 0.0192 |
| EFL AND FPCC | clean | 10.69 | 14 | 66 | 86 | 38/52 | 0.061 |
| EFL AND FPCC | soft | 10.05 | 24 | 66 | 84 | 19/32 | 0.0452 |
| EFL AND FPCC | srelabel | 12.71 | 13 | 61 | 83 | 51/39 | 0.995 |
| EFL OR FPCC | relabel | 26.54 | 4 | 38 | 50 | 50/70 | 1.2e-05 |
| EFL OR FPCC | clean | 10.37 | 2 | 67 | 85 | 44/69 | 0.0368 |
| EFL OR FPCC | soft | 10.16 | 18 | 65 | 88 | 38/44 | 0.399 |
| EFL OR FPCC | srelabel | 24.51 | 4 | 37 | 52 | 54/67 | 6.97e-05 |
| mean(EFL,FPCC) | relabel | 16.15 | 13 | 54 | 70 | 55/51 | 0.0715 |
| mean(EFL,FPCC) | clean | 10.57 | 16 | 63 | 85 | 33/50 | 0.0843 |
| mean(EFL,FPCC) | soft | 10.23 | 23 | 65 | 84 | 21/30 | 0.0723 |
| mean(EFL,FPCC) | srelabel | 17.00 | 9 | 48 | 66 | 55/55 | 0.0364 |
| oracle (ceiling) | relabel | 3.04 | 28 | 119 | 125 | 86/14 | 1.1e-14 |
| oracle (ceiling) | clean | 5.04 | 14 | 79 | 117 | 82/21 | 3.58e-11 |
