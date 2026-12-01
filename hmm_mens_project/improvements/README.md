# Causal pooling safeguard and dynamic benchmark extension

Run from the project root:
```
python improvements/improve.py
python improvements/analyze_improvements.py
python improvements/build_update.py
```
These scripts use existing parent modules and the bundled public-data vintage. The new simulation seeds differ from all preceding studies. The 2026 real holdout was not scored in the first report. It is a new time segment of the SAME dataset family, not independent markets. Protocol was written before running new results.

FrozenGate selects once on validation from HMM-PCA10, HMM-PCdiagAll, pooled MENS, pooled linear, and validation-tuned EWMA. RollingGate selects from the same experts using mean one-step QLIKE over the last100 observations; it updates history AFTER predicting the current outcome. It starts with the last100 validation losses. EWMA parameters are selected on validation from lambda=.97/.99/.995 and identity stabilization=.05/.2; frozen after selection. All expert scores use one training-fitted marginal transform.

A wider menu alone cannot detect an unforeseen change: the frozen validation segment still comes from the old mechanism. RollingGate is deliberately adaptive, but has no universal no-regret or consistency theorem here. Loss of state separability and a change in conditional correlation are distinct. The simulation metric targets realized-state latent correlations; the selection score targets common-coordinate conditional second moments. These objectives need not rank methods identically.

Outputs include all replication/segment errors, selection allocations, daily holdout losses, bootstrap intervals at block lengths5/20/63, and exact future-perturbation checks for all eight forecasts. New fitted HMMs are not the published Fiecas et al. shrinkage-HMM algorithm. A tuned EWMA is a stronger comparator than the original fixed .97/.05 benchmark, not an exhaustive state-of-the-art comparison.
