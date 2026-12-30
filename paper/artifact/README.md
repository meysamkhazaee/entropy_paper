# LFP: learned fault posterior. Replication package

For the paper *One Posterior, Two Tasks: Detecting Coincidentally Correct Tests and Localizing Faults with a Fault Posterior Learned
from Past Bugs*, Meysam Khazaei and Saeed Parsa.

| File | Content |
|---|---|
| `lfp-artifact.zip` | code, frozen models, hypotheses, per-bug results, log of experiments, predictions of the compared detectors |
| `lfp-data.zip` | coverage, execution counts, outcomes and fault labels of 854 Defects4J and 231 BugsInPy bugs |
| `lfp-traces.zip` | the sequence of executed points of every test of these bugs (needed for the execution-order features) |

Extract all three into the same folder; they share the top-level directory `lfp-artifact/`.

## Quick start

Python 3.12 is needed. `requirements.txt` lists the versions we used.

    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt        # CPU build of PyTorch
    ./reproduce.sh quick                   # the hypothesis tests, from the stored per-bug results

With the other two archives:

    ./reproduce.sh fresh                   # LFP on V2-fresh
    ./reproduce.sh v12                     # LFP on V1-test
    ./reproduce.sh python                  # LFP on BugsInPy
    ./reproduce.sh v3new                   # LFP-R on V3-new
    ./reproduce.sh omission                # LFP-R on V3-omission and V2-omission
    ./reproduce.sh train                   # learn LFP again on the Dev bugs

`v3new` and `omission` also need a checkout of Defects4J 3.0.1, because the stack traces of the failing tests are read from its `trigger_tests` files:
set `D4J_PROJECTS` to its `framework/projects` folder. They recompute LFP-R, LFP-R-noname and the retrained LFP; the direct classifier is
not shipped, only its per-bug results (`lfpx_base.py` and `lfpx_freeze.py` train it).

Each of these compares its output with the shipped results and prints `OK` or `DIFFERENT`. On a desktop computer (Linux,
limited to 17 GB of memory and 12 CPUs), `fresh` and `train` took 5 minutes each and `v12` 28 minutes. They write intermediate files of
about 11 GB to `work/method/lfp/`; these are Python pickles made by your own run, none are shipped.

## Where to find what

| Paper | Files in `experiments/method/results/` | Script in `experiments/method/` |
|---|---|---|
| Tables 4-6, 8, 9, V1-test | `lfp_test_v12/` | `lfp_test_eval.py test` |
| Tables 4, 5, 8, 9, V2-fresh | `lfp_fresh/`, `lfp_fresh_sota/` | `lfp_eval.py`, `lfp_primary.py` |
| Tables 4, 5, 8, 9, BugsInPy | `lfp_bugsinpy/`, `lfp_bugsinpy_sota/`, `lfp_bugsinpy_stats.txt`, `bugsinpy_excluded.csv` | `lfp_bugsinpy.py`, `lfp_eval.py`, `lfp_bugsinpy_stats.py` |
| Tables 4, 5, 8, 9, 11, V3-new | `lfpx_v3new/`, `v3new_excluded.csv` | `lfpx_eval.py`, `lfpx_v3new_posthoc.py`, `lfpx_repro.py` |
| Tables 4, 5, 8, 9, 11, V3-omission; V2-omission | `omission/` (`labels.json`: faulty points), `omission_labels.txt` (check of the label rule) | `om_labels.py`, `om_eval.py`, `om_posthoc.py`, `om_repro.py` |
| Development of LFP-R | `lfpx_lopo.txt` | `lfpx_dev2.py`, `lfpx_lopo.py`, `lfpx_freeze.py` |
| Table 7 | `lfp_dev_protocol_ab.txt`, `lfp_dev_protocol_core.txt` | `lfp_protocol.py` |
| Table 10 | `lfp_fresh_rq3_frozen/` | `lfp_rq3_fresh.py`, `lfp_rq3_post.py` |
| Table 11, V2-fresh | `lfp_fresh_rq5/` | `lfp_rq5.py` |
| Learned formula combinations | `lfp_fresh_learned_frozen/`, `lfp_dev_learned.txt` | `lfp_learned_fresh.py` |
| Generative posteriors | `lfp_fresh_bayes_frozen/`, `lfp_dev_bayes.txt` | `lfp_bayes_fresh.py` |
| Public coverage | `uw/` | `uw_build.py`, `uw_eval.py` |
| Run time | `lfp_runtime.txt` | `lfp_time.py` |
| Bugs with CC tests only | `lfp_withcc.txt` | `lfp_withcc.py` |
| Attempts that failed | `lfp2_cv_LFP.txt`, `lfp_cal_cv.txt`, `lfp_dev_ef1.txt` | `lfp2.py`, `lfp_cal.py`, `lfp_ef1.py` |

- Names in the result files: `LFP-1, 16 Dec` is LFP in the paper (dated by its freeze), `LFP-1, retrained` is "LFP, retrained", `FPCC-F1` is FPCC, `fresh` in
  `omission/` is V2-omission and `v3new` there is V3-omission.
- `experiments/method/lfp.py` holds the features and the model, `lfp_frozen.json` the frozen weights and thresholds;
  `lfpx.py`, `lfpx_data.py` and `lfpx_frozen.json` hold the same for LFP-R.
- `paper/preregistration.md`, `paper/preregistration_fresh.md`, `paper/preregistration_bugsinpy.md`, `paper/preregistration_v3new.md` and `paper/preregistration_omission.md` hold the hypotheses and their addenda. `PROVENANCE.txt` lists the
  commits that changed them, with dates. The protocol is self-imposed and was not registered with a third party.
- `EXPERIMENT_LOG.md` describes all experiments on CC detection and localization, including the failed ones.
- `tools/defects4j_instrumenter/` records the Java traces, `experiments/bugsinpy/` the Python traces (Docker is needed).

## Data format

`work/method/features_full/` holds the v1.2 bugs (Dev and V1-test; `experiments/method/split.json` has the split) and
`work/method/features_fresh/` the bugs of V2-fresh, `work/method/features_v3new/` those of V3-new, `work/method/features_bugsinpy/` those of BugsInPy. There is one NumPy file per bug, read by `harness.load`:

| Array | Meaning |
|---|---|
| `test_name`, `test_status`, `test_cc`, `test_trace` | per test: name, outcome (`T` = passed), CC label (1 / 0 / -1 = unknown), index of its trace |
| `uni_ptr`, `uni_idx`, `uni_cnt` | execution counts of points per distinct trace (CSR matrix) |
| `ng2_*`, `ng3_*` | counts of point pairs and triples per trace (execution order) |
| `pt_file`, `pt_line`, `pt_function`, `files` | source location of each point |
| `fault_points` | faulty points |

`work/traces/<project>/v<bug>/relevant/traces.bin.zst` holds the raw traces; `tools/defects4j_instrumenter/DATASET_FORMAT_README.md`
describes the format and `lfp_order.py` reads it. The instrumenter records such traces and `extract.py` turns them into the `.npz` files.

## What is not included

- The manual labels of omission faults of Pearson et al. (ICSE 2017) carry no licence. The check of our label rule (`om_labels.py check`) uses the points derived from them. To run the instrumenter on v1.2 bugs, build
  `labels/fld.tsv` from https://bitbucket.org/rjust/fault-localization-data as described in its `PROVENANCE.txt`. The data archive already
  contains the resulting faulty points.
- The public GZoltar coverage used in Section 5.1: https://fault-localization.cs.washington.edu. `uw_build.py` converts it.
- The public code of TriCoCo and EVANS. Our versions are in `sota.py`; their predictions on our traces are in `work/method/sota/`.

## Licence

Code: MIT (`LICENSE`). Results and data: CC BY 4.0 (`LICENSE-DATA`). Test, class and method names come from the Defects4J and BugsInPy projects.
