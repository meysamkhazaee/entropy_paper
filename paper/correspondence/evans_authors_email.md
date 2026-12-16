**To:** yanlei@cqu.edu.cn (corresponding author)
**Cc:** chunyanliu@cqu.edu.cn, huanxie@cqu.edu.cn
**Subject:** EVANS (ASE 2025): questions about the artifact and reproducing Table III

Dear Prof. Lei, dear Chunyan Liu, dear Huan Xie,

I am working on coincidental correctness (CC) detection and read your ASE 2025 paper, "Sifting Truth from
Coincidences", with great interest. I would like to include EVANS as a baseline in a study on Defects4J, and I want
to be sure that I represent it correctly.

I started from your artifact (anonymous.4open.science/r/EVANS-B651) and ran the approach on coverage that I
collected myself for Defects4J v1.2. So far I have not been able to get close to the values in Table III, and I
suspect that I am missing some steps. Could you please help me with the following questions?

1. **Decision rule.** `TrainWeaklySModel.infer()` returns the unlabeled tests sorted by score, and `_find_cc_index()`
   ends there. How is the score turned into a CC / non-CC decision? If a threshold is used, what is its value, and is
   it the same for all programs?
2. **Direction of the score.** In `_data_prepare()`, (HN, failing) pairs are labelled [0, 1], while (failing, failing)
   and (HN, HN) pairs are labelled [1, 0]. `infer()` then uses `softmax(output)[:, 1]`, which I read as the
   probability that the test is *different* from the failing test. Is a high score meant to indicate CC, or have I
   misread this?
3. **Versions with one failing test.** In that case no (failing, failing) pair is created, so every training pair that
   contains the failing test is labelled "different". This applies to more than half of the versions in my data.
   Do you treat these versions differently?
4. **Progressive fine-tuning and adaptive weights (Section III-D).** I could not find these steps in the artifact, and
   `self_supervised_model.py` is empty. Could you share the code? Also, which data forms the validation set used for
   stopping, and does it use CC labels?
5. **Averaging in Table III.** Are precision and recall averaged over the versions of a program, and is F1 computed
   from those averages? How are versions without any CC test handled?
6. **Data.** The artifact contains the coverage matrix of Chart only as a sample. Would it be possible to share the
   matrices and faulty-line labels for all 395 versions, or the per-version results behind Table III?

If a complete version of the code is available, that alone would probably answer most of these questions. I am of
course happy to share my re-implementation, my data and my per-version results, so that you can check whether I have
made a mistake.

Thank you very much for your time and for making the artifact available.

Kind regards,
[Your name]
[Affiliation]
