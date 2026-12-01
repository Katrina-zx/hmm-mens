# HMM–MENS reproducible research project

## Latest improvement stage

The report now begins with four update pages followed by the preserved baseline study. See `improvements/UPDATE.md` for fresh simulations, a previously unscored2026 time holdout, pooling safeguards and a validation-tuned EWMA comparator. Run `python improvements/improve.py`, `python improvements/analyze_improvements.py`, `python improvements/build_update.py` to reproduce this stage. Running the original `build_report.py` alone produces only the baseline report; run the update builder afterward for the combined version.

The important finding is conditional: rolling selection reduces shock-scenario errors but costs about1.1% in the stable scenario. In the2026 holdout both gates choose EWMA throughout; that gain must not be attributed to better HMM estimation or incremental rolling selection.

Start with HMM_MENS_Complete_Report.docx (Chinese executive summary, English research report), or REPORT.md. This is a complete study of the stated experimental protocol, not a claim of top-journal acceptance or a repaired general asymptotic theorem.

## Reproduce

Use Python 3.11+ and install `pip install -r requirements.txt`. From this directory:

```
python verify_manifest.py
python verify_project.py
python complete_experiments.py --part simulation
python complete_experiments.py --part real
python analyze.py
python build_report.py
```

The main scripts also work when called by absolute path. Experiments use one BLAS thread. They overwrite their own results. Use a copy to preserve this delivered snapshot. The full computation may take several minutes or longer depending on machine. Building the report from bundled results is quick.

`Reproduce_Colab.ipynb` provides an upload-and-run entry point. No private credentials or paid data are required. `download_data.py` leaves bundled bytes intact by default; `--replace` obtains the current public vintage, which may change historical values.

## What each part does

- complete_experiments.py: fresh paired drift experiments and chronological real-data evaluation.
- run_experiment.py: rank scores, nonlinear and linear shrinkage, numerical verification.
- run_hmm_experiment.py: penalized Gaussian HMM and exact-path checks.
- trial.py / select_trial.py: previously verified filtering and common-dimensional scoring helpers. Their original standalone experiment entry points are preserved; use complete_experiments.py for this release.
- verify_project.py: component checks and independent score/bound identities.
- analyze.py: paired simulation intervals, daily block-bootstrap intervals, annual tables, charts.
- build_report.py: full Word and Markdown report generated from result tables.
- data/: source archive, cleaned decimal-return panel, provenance/checksum.
- results/: every simulation replication, daily real-data score, diagnostics, intervals and figures.
- prior_validation/: prior-stage tables used in the report.
- prior_evidence/: archived code/results for prior audits and experiments; these were not all rerun this turn.

## Fixed design

40 new histories x 5 stress scenarios; p=50, train400/validation200/test400. Models fitted once per history, reused across scenarios. Real panel: 49 value-weighted US industry portfolios; rolling train504/validation126/test63, 2010–2025. Two-state candidates: PCA10 full covariance and all-PC diagonal covariance; tau10, three initializations, max200 EM iterations. Fit and selection use only past data. No hidden-state truth is used in selection.

Primary real outcome is a Gaussian covariance score on training-ECDF normal scores; it targets a conditional second moment. It is NOT raw-return covariance accuracy, state classification accuracy or portfolio profit. Historical data are revised; this is not a point-in-time-vintage trading backtest. The HMM model is a working approximation, and estimated groups do not automatically satisfy MENS iid/copula assumptions.

## Evidence and provenance

`protocol.json` was written before the new results; `environment.json` records installed packages; `SHA256SUMS.json` preserves the artifact snapshot. Independent new component checks are in results/verification.json. Earlier 48 R-code checks and 240-dataset validation selection results are explicitly archival.

Public data: Kenneth R. French Data Library (copyright Eugene F. Fama and Kenneth R. French); retain attribution and consult source terms for redistribution. Author reference code in prior audit archives retains original attribution; it is distinct from this project's Python implementation. No originality claim is made for HMM filtering, Ledoit–Wolf shrinkage, MENS or the elementary inequalities.
