# Pre-registration, addendum 11: omission faults (written 2026-12-29, before any method was run on these bugs)

**Why.** V2-fresh and V3-new left out 58 and 82 bugs, nearly all because their fix only adds code, so that no buggy line can be labelled. About a third
of V3-new is therefore missing from the results. No method has been evaluated on these bugs. The frozen models are applied to them without any change.

**State of knowledge.** All results on the other bugs of the paper are known. Of the bugs below, the traces, the patches and the number of bugs that get a
label were seen; no CC label counts, no ranks and no output of any method. Trace features were extracted earlier for all traced bugs, without labels.

**Labels** (`experiments/method/om_labels.py`). An insertion inside a method is represented by the executable lines next to it in the same method: the last one
before the insertion position and the first one at or after it. Whole new members (methods, fields, classes), imports, comments and bare braces give no label; a bug
without any label stays excluded. A CC test is, as before, a passing test that executes a labelled point. The rule was chosen among three (both neighbours, previous, next)
on the 113 omission bugs of Defects4J v1.2 with the manual labels of Pearson et al. (2017): both neighbours share a line with the manual labels in 94 % of the bugs,
the F1 between the two sets of CC tests is 0.90 on average (median 1), the Ochiai rank is identical in 87 % (`results/omission_labels.txt`).

**Bugs.** *Primary set:* excluded bugs of V3-new that get a label (71 expected); their projects are in no training data.
*Secondary set:* excluded bugs of V2-fresh that get a label (56 expected); other bugs of these projects are in the training data of LFP-R, so this set does not decide the hypotheses.
The rule is not applied to BugsInPy, because no manual labels exist to check it on Python.

**Methods.** Exactly those of addendum 10, with the same files (`lfpx_frozen.json`, `lfp_frozen.json`, `direct_frozen.pkl`): LFP-R, LFP-R-noname, LFP-1 retrained, LFP-1 of
16 December, direct classifier, TriCoCo (four hours per bug), FPCC, Tech-I, Tech-II, coverage similarity, every passing test, Ochiai, DStar.

**Primary hypotheses** (primary set only; two-sided Wilcoxon over bugs, Holm over the seven; ranks on the log scale):
per-bug F1 of LFP-R vs 1. TriCoCo, 2. FPCC, 3. direct, 4. LFP-1 retrained; rank of the first faulty line of LFP-R vs 5. Ochiai, 6. LFP-1 retrained; 7. rank of LFP-R-noname vs Ochiai.
Everything else is descriptive, including the same comparisons on the secondary set.

**Rules.** `om_eval.py build`, TriCoCo, then `om_eval.py run` once. Repairs only if something crashes, without touching labels, models, thresholds or metrics.
The result is reported whatever it is.
