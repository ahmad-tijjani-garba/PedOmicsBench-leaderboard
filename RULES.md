# Submission rules

**1. Use the fixed splits.** Predict every test fold for seeds 42, 43 and 44. For each fold, fit everything on the
training folds only: feature selection, scaling, imputation, tuning and early stopping.

**2. Do not use label sources.** Subtype tasks run under strict exclusion. Each task lists its allowed data types in
`truth/tasks.json`, and the checker refuses any other. Do not bring an excluded data type back through external data or
through labels derived from it. Ependymoma and low-grade glioma have no allowed data type, so they are not scored.

**3. Declare what you used.** Name every data type, and every external dataset or pretrained model. Say whether any of
them contains patients from OpenPedCan. Batch variables (cohort, library, platform, array) may not be model inputs.

**4. Predict every patient.** A patient needs one prediction per seed if they have at least one of your declared data
types. If your method needs all of them, set `complete_case` to true; it is then scored only on patients who have them all.

**5. Share the code.** `code_url` must be a public link that reproduces the predictions.

**6. Do not tune on this leaderboard.** All labels are public, so scores can be over-tuned. Choose your final model with
the training folds, and say in the description how many variants you tried. Send one entry per method, not one per variant.

By submitting, you agree that your predictions and entry are published under CC BY 4.0.

## How to submit

1. Fork this repository and add one folder, `submissions/your-method-name/`, holding two files:
   - `submission.json`: see `examples/submission.json`;
   - `predictions.csv`: columns `task,patient,seed,prediction`. The prediction is a class name, or a risk for survival
     tasks (higher = earlier death).

   `scripts/make_submission.py` writes both from `pedomicsbench.evaluate()` reports.
2. Check it: `pip install -r requirements.txt`, then `python scripts/score.py check submissions/your-method-name`.
3. Open a pull request. It is checked and scored automatically, and the result appears in the check's summary.
4. A maintainer reads the entry and merges it. The leaderboard then updates itself.

## How scores work

- **Score:** balanced accuracy for classification and the C-index for survival, computed in each test fold and averaged
  over folds and seeds.
- **Batch reference:** the best prediction from a single batch variable, or from no information, on the same patients.
  It is the best of up to five, which slightly favours the reference.
  It uses a simple per-level rule, so it can differ slightly from the fitted references in the paper.
- **Margin:** score minus batch reference, with a 95% interval from 1,000 paired bootstrap samples of patients. Models are
  not refitted, so the interval does not cover training variation. Intervals are not corrected for multiple comparisons.
- **Comparing methods:** methods that use different data types are scored on different patients. Compare scores directly
  only when the data types and patient numbers match.
- **Copy number:** gains and losses are counted against each tumour's estimated ploidy, not against two copies. In 336 of
  1,130 exome-sequenced patients this calls more than 80% of genes lost. All scores here use these released calls. If you
  recode copy number, say so in the description.

## Labels on entries

| Label | Meaning |
|---|---|
| Baseline | Scored from the predictions behind the PedOmicsBench paper |
| Submitted | We scored the predictions; how the model was trained is the authors' statement |
| Verified | A maintainer also ran the code and reproduced the score |

The checker reads data files only and never runs submitted code. It cannot detect a model trained on test patients, so
entries that break the rules may be removed. To report a problem, open an issue.
