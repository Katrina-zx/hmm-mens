# 第二阶段改进：允许合并，并根据新表现更新选择

2026年11月29日 · 本次更新置于前四页；后附第一阶段完整报告，保留原始结果供对照。

上次发现：规律稳定时，HMM 分组有帮助；两个状态合并或切换加快时，强行维持原来的分组可能有害。本轮不只调 HMM 参数，而是给方法一个退路：必要时使用合并估计，并允许根据已经发生的预测表现改变选择。

| 版本 | 实际做法 |
|---|---|
| 原选择器 | 验证集只在两个 HMM 中选一个，测试期不改变选择。 |
| FrozenGate | 验证集还可以选择合并 MENS、合并线性收缩、调参后的 EWMA；之后固定。 |
| RollingGate | 在同一候选集合中，根据最近100次已发生的预测损失更新选择。当前结果只能用于下一次选择。 |
| 更强的 EWMA 对照 | 验证集从6组预先指定的衰减/稳定化参数中选择；不读取测试结果调参。 |

新模拟使用全新种子：40段历史×5种情景，共200个情景测试。旧真实数据已用于发现问题，本轮没有将其重新包装成独立验证；新增2026年此前未评分的时间段。

| 情景 | 原方法误差 | 滚动选择误差 | 相对变化 |
|---|---|---|---|
| abrupt_rotation | 0.6277 | 0.4780 | -23.8% |
| collapsed_states | 0.3545 | 0.2115 | -40.3% |
| fast_switch | 0.3821 | 0.3568 | -6.6% |
| gradual_rotation | 0.4208 | 0.3941 | -6.3% |
| stable | 0.2693 | 0.2723 | +1.1% |

四种变化情景的误差降低约6%–40%，但稳定情景增加约1.1%；对应成对区间均未跨零。不同情景共用训练历史，不能把200个情景当作200个彼此独立的重复实验。单纯增加候选而不更新选择，在这些模拟中没有改变原来的选择。

新增真实测试覆盖 2026-01-02 至 2026-09-30，共 187 个交易日。三个验证段都选择 EWMA，滚动方案也始终选择它，平均分数0.7075，优于原HMM方案0.9453。这里改善来自允许使用更强的替代方法，不是HMM本身变强；也没有证明滚动切换相对一次性选择的额外收益。

# A. Fresh simulations and adaptation costs

The design was fixed before the new results: seeds867100–867139, p50, train400/validation200/test400. Each training history is reused across stable, abrupt coordinate permutation, gradual permutation interpolation, stay-probability change .9→.55, and collapsed-state scenarios. All covariance targets and marginal distributions match the preceding stress definitions. The new selector has no access to the change time or state labels.

| Scenario | Rolling minus original | Paired 95% interval |
|---|---|---|
| abrupt_rotation | -0.14970 | [-0.15510, -0.14430] |
| collapsed_states | -0.14302 | [-0.14841, -0.13763] |
| fast_switch | -0.02534 | [-0.02962, -0.02107] |
| gradual_rotation | -0.02666 | [-0.03111, -0.02220] |
| stable | 0.00302 | [0.00143, 0.00461] |

The primary simulation metric is mean relative Frobenius error against realized-state latent correlation. Selection instead uses a common-dimensional predictive QLIKE score. These objectives are related but not identical. Paired intervals use independent histories as the replication unit, with no multiplicity adjustment. First100 and last100 segments are supplied to distinguish immediate shock costs from later adaptation.

The frozen gate can select pooling only if validation already favors it. It cannot foresee an unannounced test-period collapse. The rolling gate can respond after observing consequences of a change. The validation-tuned EWMA comparator is important: improvement over the old weak fixed EWMA is not by itself evidence of a novel algorithmic advantage. All eight methods and every replication are retained.

# B. Previously unscored 2026 time holdout

This extension uses the same preserved French49 September2026 archive, but only dates after the first report’s 2025-12-31 test cutoff. At each origin, training504/validation126 precede a nonoverlapping test block of at most63 trading days. Both candidates, pooled estimators and EWMA parameters are fitted/selected using only past observations. Rolling loss histories reset to the last100 validation observations in each new coordinate system.

| Method | Mean one-step QLIKE |
|---|---|
| EWMAselected | 0.707535 |
| FrozenGate | 0.707535 |
| RollingGate | 0.707535 |
| OriginalSelector | 0.945309 |
| PCdiagAll | 0.945309 |
| PCA10 | 1.066830 |
| PooledMENS | 1.071596 |
| PooledLinear | 1.152419 |

| Comparator | Rolling minus comparator | 95% block20 interval |
|---|---|---|
| EWMAselected | 0.000000 | [0.000000, 0.000000] |
| FrozenGate | 0.000000 | [0.000000, 0.000000] |
| OriginalSelector | -0.237774 | [-0.307697, -0.177884] |
| PCA10 | -0.359295 | [-0.445024, -0.281164] |
| PCdiagAll | -0.237774 | [-0.307697, -0.177884] |
| PooledLinear | -0.444884 | [-0.560584, -0.338385] |
| PooledMENS | -0.364061 | [-0.462929, -0.275911] |

All three validation segments chose EWMAselected; RollingGate also chose it on all187 test days. Consequently all three forecast sequences coincide exactly, giving zero paired differences. The gain over the original HMM selector therefore comes from including a stronger alternative, not incremental rolling adaptation or improved HMM estimation. Block-bootstrap intervals use2000 resamples; lengths5 and63 are sensitivity analyses. This short holdout cannot establish long-run superiority or profitability.

The new run fitted 80 simulation HMM candidates and 6 real-data candidates; 80 and 6 respectively met the stopping rule. For all eight forecast outputs, replacing later test observations preserved earlier predictions: 1624 comparisons passed. These checks establish the implemented causal ordering, not the accuracy of the model assumptions.

This holdout is genuinely new to the project’s scoring procedure, but is not an independent asset universe or a point-in-time historical database. The method was designed after seeing prior failure cases. No further parameter changes were made after inspecting this holdout. Future tuning must be separated from future confirmatory evaluation.

# C. A limit on what adaptation can guarantee

## Proposition: an unforeseen change cannot be perfectly anticipated

Consider two data-generating worlds with identical distributions of all observations available before a forecast. Their next conditional second-moment targets are distinct symmetric matrices Q0 and Q1. Any causal estimator M has the same distribution in both worlds at this time. Assume finite squared Frobenius risk. Then the larger of its two risks is at least ||Q0-Q1||_F²/4.

Proof. For every realized M, the average of ||M-Q0||_F² and ||M-Q1||_F² equals ||M-(Q0+Q1)/2||_F² + ||Q0-Q1||_F²/4. Take expectation under the shared history law and drop the nonnegative first term. The maximum of the two risks is no smaller than their average. The identity holds even if M uses independent randomization.

This elementary bound does not establish that RollingGate is optimal. It explains why a once-selected model cannot be guaranteed to avoid the first error after a completely unforeseen change. Adaptation can reduce subsequent errors, at the cost of finite-window noise and delayed switching. No universal dynamic regret bound or estimated-group MENS consistency theorem is claimed.

## Interpretation and reproducibility

The concrete improvement is to let the procedure decline regime separation and to monitor completed forecast losses. The new benchmark tunes EWMA on validation, giving a materially stronger comparison. These are testable modifications rather than a claim that every theoretical gap has been closed. Published shrinkage-HMM implementations and broader dynamic-factor competitors remain distinct unfinished comparisons.

Run python improvements/improve.py, then python improvements/analyze_improvements.py, then python improvements/build_update.py from the project root. Existing numerical dependencies suffice. The update builder starts from its preserved Baseline_Report.docx, so rerunning it does not duplicate these pages. Updated results, allocations, checks and protocol are in improvements/results and improvements/protocol.json.

For the first-stage definitions, assumptions, complete rank-lemma counterexample, historical simulations and2010–2025 results, see the following preserved baseline report. The new stage has fresh simulation and time-holdout evidence; it does not retroactively convert the earlier exploratory design into a preregistered study.


# Preserved baseline study

# HMM–MENS：状态分组何时有帮助？

完整研究报告与可复现实验 | 2026年11月29日

When Does Regime Separation Help? Validation-Selected HMMs and Nonlinear Shrinkage of Rank Correlations

## 先看这一页

我们完成了一个有代码、有模拟、有真实数据检验的研究版本。问题是：先用 HMM 分组，再用 MENS 估计相关关系，到底什么时候值得做？

结论不是“分组永远更好”。在稳定、差异明确的模拟状态下，它有优势；当两个状态消失或切换方式改变时，原先选好的模型可能不如直接把数据合在一起估计。这些失败案例本身就是研究结果。

本轮新增 5 种情景、每种 40 次模拟；真实数据使用 49 个美国行业组合，按时间滚动完成 64 个测试段，共 4024 个交易日。训练、验证、测试分开，预测不读取未来数据。

真实数据总体上支持分组后的 MENS：预测分数优于合并 MENS 和合并线性收缩。但验证集自动选择与固定使用全主成分模型几乎一样，不能说选模型这一步在真实数据上额外带来了收益。预测分数不是分组正确率或投资收益。

| 真实数据方法 | 平均预测分数（越低越好） |
|---|---|
| PCdiagAll | -0.11288 |
| SelectedMENS | -0.11286 |
| PooledMENS | -0.09862 |
| SelectedLinear | -0.09522 |
| PooledLinear | -0.07491 |
| PooledSample | -0.06103 |
| PCA10 | -0.02047 |
| EWMA | 0.29040 |

研究完成与顶刊录用是两回事。这个版本可用于导师讨论、复现和论文修改；尚不能宣称顶刊级原创理论或普遍战胜现有方法。报告保留全部负面结果，没有根据测试结果反复改模型。


# 1. Abstract and research question

We study a two-stage estimator of regime-dependent latent correlation matrices. A regularized, zero-mean Gaussian working hidden Markov model is fitted to training-only normal scores. Two candidate representations are retained: a ten-component full-covariance HMM and an all-component diagonal-covariance HMM. Hard training groups are separately reranked and processed by nonlinear shrinkage. Validation selects a representation using a common-dimensional, one-step covariance score. The selected estimator is then evaluated without refitting on the test block.

Earlier stationary experiments selected the lower-error test candidate in 225 of 240 datasets (93.75%). This is a retrospective model-selection success rate, not a hidden-state classification accuracy. The new extension introduces five paired stress scenarios and a rolling application to 49 US industry returns. Its purpose is to identify when separation helps and when pooling is safer, rather than to demonstrate universal superiority.

Our theoretical contribution is a set of elementary, explicitly proved identities and bounds: proper second-moment scoring, decomposition of matrix error into estimation and state-weight error, and a validation-selection bound that isolates distribution shift. We also retain a counterexample to an operator-norm approximation in the supplied MENS v1. We do not establish asymptotic optimality for MENS applied to estimated HMM groups.

## Position relative to prior work

Shrinkage within multivariate HMMs predates this project: Fiecas et al. [1] regularize regime covariance estimation within EM. Thus HMM plus shrinkage is not itself a novelty claim. Ledoit and Wolf [2] develop nonlinear spectral shrinkage in high dimensions. The supplied MENS manuscript [3] motivates rank-based nonlinear shrinkage under nonparanormal assumptions. Our implementation is a two-stage working procedure, not a reproduction of the estimator of [1], and we do not claim to outperform that published algorithm without implementing it.

The concrete research contribution is a reproducible separation-and-selection study with falsification experiments, an explicit distinction between latent correlations and raw covariance, and theory that states where guarantees stop. An exhaustive literature review and a direct comparison with modern dynamic covariance models remain prerequisites to a top-tier submission.


# 2. Model, target and assumptions

Let S_t be a two-state Markov chain. In the simulation, Y_t conditional on the full state path is independent with distribution N(0,R_{S_t}), where diag(R_s)=1. Observed X_tj = F_t5^{-1}(Phi(Y_tj)); the t5 distribution is a marginal transformation, not a multivariate t copula. The primary simulation target is R_{S_t}. A prior-weighted estimate is made before seeing X_t.

The baseline transition matrix has diagonal entries 0.9. With a stationary initial distribution and fixed emissions, the entire process is stationary. HMM states are therefore not labels for “stationary” versus “nonstationary”. In the stress suite only, emissions or transition probabilities change after the validation period.

| Condition | Role and status |
|---|---|
| Independent rows within a state | Holds conditional on the true simulated state path; not automatically for estimated groups. |
| Monotone continuous Gaussian-copula margins | True in each simulated state; mixtures and selected groups need not retain this property. |
| Bounded positive population spectrum | Block correlations with rho .2/.6 have eigenvalues in [.4,3.4]. |
| p/n tends to a positive constant | An asymptotic framework, not verified by a single finite simulation. Use group sample size. |
| Oracle marginal transform | Known CDF yields exact Gaussian scores; finite empirical ranks do not. |
| Separated, delocalized spikes | Needed for spike-specific claims in MENS; not used here. |

## Three targets must remain distinct

Latent correlation is not raw-return covariance. Even with correct marginal standard deviations D, D R D generally does not recover raw covariance under nonlinear margins. For X_j=exp(Y_j) and latent correlation rho, raw correlation is (exp(rho)-1)/(e-1), not rho. At rho=0.5 it is approximately 0.3775.

On real data, a training-ECDF transform produces a common score vector Z_t. Our predictive loss targets its conditional second moment E[Z_t Z_t′ | past]. This need not have unit diagonal or zero conditional mean. Correlation-normalized predictions are therefore a constrained working family, not an exact conditional covariance model.


# 3. Estimation and leakage controls

For n training rows, normal scores are Phi^{-1}(rank/(n+1)), using average ranks for ties. Test and validation scores use only the training empirical CDF, with probability clipping at .5/(n+1) and 1-.5/(n+1). Training scores determine a PCA basis; eigenvalues are floored at 1e-10 for whitening. PCA10 retains ten components with a full state covariance; PCdiagAll retains all p components with diagonal state covariances.

Both HMM candidates use two states, three data-only initializations, at most 200 EM iterations, and covariance penalty tau=10. The covariance M-step is (sum_t gamma_ts z_t z_t′ + tau I)/(sum_t gamma_ts + tau); the diagonal version retains its diagonal. The initialization with the highest penalized observed-data objective is retained. Convergence certifies a stopping rule, not a global maximum.

Training states are assigned by smoothed posterior argmax. Within each group, raw observations are reranked, then the sample normal-score matrix is spectrally shrunk by MENS and normalized to unit diagonal. If either group contains at most p observations, both state estimates fall back to the pooled estimator. The implementation covers only the nonsingular p<n branch; it does not silently fit a singular-case formula.

Filtering propagates the last training posterior into validation and then into test. At each test time, the prior probability produces the matrix prediction before the current observation updates the filter. Validation compares the two candidates using (log det M + z′M^{-1}z)/p in the same original coordinates. Comparing a ten-dimensional HMM likelihood with a 49- or 50-dimensional likelihood is not used.

Benchmarks share the same score coordinates and chronology: pooled MENS, pooled Ledoit–Wolf linear shrinkage, pooled sample correlation, and EWMA with lambda=.97 and .05 identity stabilization. The real-data same-group linear ablation replaces only the downstream estimator in the MENS-selected HMM. It is an ablation, not a separately validation-tuned linear competitor. EWMA updates after observing each outcome; its parameters are fixed rather than test-optimized.

Every real-data candidate undergoes a future-perturbation test: replacing the later half of test scores leaves earlier predictions unchanged. Validation selection never receives test labels or test scores. Simulation state labels are used only to generate/evaluate the data. Frozen stress models deliberately receive no post-change refit.


# 4. Theory that can be proved directly

## Proposition 1: the score targets a second moment

For a past-measurable positive definite M, let Q=E[ZZ′ | past] be positive definite and finite. Conditional expected unnormalized score is log det M + tr(M^{-1}Q). Its excess over M=Q equals sum_i (lambda_i - log lambda_i - 1), where lambda_i are eigenvalues of M^{-1/2} Q M^{-1/2}. Each summand is nonnegative and vanishes only at one. Thus Q uniquely minimizes the expected score. This requires a second moment, not Gaussian observations.

Proof: substitute E[Z′M^{-1}Z]=tr(M^{-1}Q), subtract log det Q+p, and diagonalize M^{-1/2}QM^{-1/2}. This proves a scoring property, not that the proposed constrained predictor estimates Q consistently. If the conditional mean is nonzero, Q is covariance plus the mean outer product.

## Proposition 2: state-weight and estimation errors

Let q and pi be probability vectors, R_s true matrices, and Rhat_s estimates. For two states, triangle inequality gives:

||sum_s q_s Rhat_s - sum_s pi_s R_s||_F <= sum_s q_s ||Rhat_s-R_s||_F + |q_1-pi_1| ||R_1-R_0||_F.

Proof: add and subtract sum_s q_s R_s. The remaining difference is (q_1-pi_1)(R_1-R_0). Taking norms proves the claim. Choosing pi as the realized-state indicator gives a pathwise state-matrix bound. Choosing true conditional state probabilities gives a forecast-target bound. Better state classification alone does not guarantee a better matrix: group sample size and estimation error also matter.

## Proposition 3: selection under distribution shift

For finitely many fitted candidates j, let Rv_j and Rt_j denote validation- and test-population risks, and Rhatv_j the observed validation risk. Set epsilon=max_j |Rhatv_j-Rv_j| and Delta=max_j |Rt_j-Rv_j|. If jhat minimizes Rhatv, then Rt_jhat <= min_j Rt_j + 2 epsilon + 2 Delta.

Proof: for a minimizer j* of Rt, chain Rt_jhat <= Rv_jhat+Delta <= Rhatv_jhat+epsilon+Delta <= Rhatv_j*+epsilon+Delta <= Rv_j*+2epsilon+Delta <= Rt_j*+2epsilon+2Delta. The result is deterministic conditional on fitted candidates. It does not bound epsilon for dependent observations, estimate Delta, or promise selection consistency. Structural drift appears explicitly as a failure mechanism.


# 5. A limitation of the supplied MENS theory

The supplied MENS v1 [3] asserts an operator-norm approximation between empirical normal-score and uncentered oracle second-moment matrices. Under the definitions audited in the earlier report, the following Gaussian counterexample rules out the asserted convergence to zero. The claim here concerns that formulation and version, not all nonlinear-shrinkage theory.

Take independent rows Y_i ~ N(0,I_p), p/n -> gamma>0. Let mu be their sample mean, Y_c=Y-1 mu′, S_c=Y_c′Y_c/n, and S*=Y′Y/n=S_c+mu mu′. Let Zhat be coordinatewise empirical normal scores and Shat=Zhat′Zhat/n. Each column of Zhat sums exactly to zero and its ranks are invariant to subtracting mu. For Gaussian samples, mu is independent of Y_c; hence A=Shat-S_c is independent of mu.

Put u=mu/||mu||. It is a uniform random direction independent of A, while ||mu||² -> gamma in probability. With v_n=n^{-1} sum_r Phi^{-1}(r/(n+1))² ->1, tr(Shat)/p=v_n, and tr(S_c)/p ->1. Hence tr(A)/p ->0.

The column rank permutations are independent for independent Gaussian coordinates, giving E tr(Shat²)=p v_n²+p(p-1)v_n²/(n-1)=O(p). The centered Gaussian Wishart identity gives E tr(S_c²)=p(n-1)(n+p)/n²=O(p). Therefore tr(A²)=O_P(p). Conditional spherical moments imply E[u′Au | A]=tr(A)/p and Var(u′Au | A)<=2 tr(A²)/(p(p+2)), so u′Au ->0 in probability.

Consequently u′(Shat-S*)u = u′Au-||mu||² -> -gamma. For every epsilon>0, P(||Shat-S*||_op >= gamma-epsilon)->1. This contradicts operator-norm convergence to zero. Also ||Zhat-Y||_op >= sqrt(n)||mu||, because multiplying by the normalized all-ones row removes Zhat but not Y.

The earlier 200 simulations at p/n=.5 support this argument, with the Rayleigh lower bound approaching .5. Simulation is corroboration; the argument above is the reason the claim fails.

Centering is a rank-one perturbation and can leave limiting empirical spectral distributions unchanged. Thus this counterexample does not disprove an ESD limit or independently establish failure of every oracle-risk conclusion. A repaired centered theorem, high-dimensional rank error control, and guarantees under estimated-group selection remain open in this project. Correlation normalization also generally changes eigenvectors, so an unnormalized rotation-equivariant theorem cannot simply be copied to the normalized estimator.


# 6. Stationary evidence from the previous stage

The preceding locked experiment used three correlation structures, training sizes 240 and 400, validation size 200, test size 400, p=50, and 40 replications per cell: 240 datasets and 480 HMM fits. All selected fits met the convergence criterion. One small-group case used the pooled fallback. These archived results are incorporated without claiming that this entire earlier suite was rerun in the present extension.

Shared directions used block correlations .2 and .6; the permuted case changed the second state’s coordinate groups; equal-permuted used equally strong but differently arranged blocks. Selection used validation scores only. The test state matrices were accessible only for evaluation.

| Structure | Train n | Selected error | Hindsight error | Match fraction |
|---|---|---|---|---|
| equal_permuted | 240 | 0.4339 | 0.4336 | 97.5% |
| equal_permuted | 400 | 0.4012 | 0.3975 | 90.0% |
| permuted | 240 | 0.3876 | 0.3861 | 85.0% |
| permuted | 400 | 0.3357 | 0.3348 | 97.5% |
| shared | 240 | 0.3307 | 0.3292 | 95.0% |
| shared | 400 | 0.2670 | 0.2654 | 97.5% |

The hindsight column chooses a candidate using its test error and is unattainable in practice. It is shown only to measure selection regret. The 225/240 match rate is defined by which candidate has lower test relative Frobenius error; neither the validation score nor that success event is a state-label accuracy.

Earlier temporal-neighborhood tests found that the tested five-observation probability smoothing and overlapping-window feature variants reduced performance. They are retained as negative exploratory results, not deleted to favor the final narrative. Earlier numerical audits compared 48 author R/Python cases with maximum discrepancy approximately 9.99e-11 for the covered nonsingular branch. Those author-code checks were not rerun here.

These studies motivated the frozen two-candidate protocol. They are developmental evidence; the later datasets use new random seeds. Different test suites must not be combined as if every exploratory choice had been fixed before the first experiment.


# 7. Structural-change stress test

Forty fresh training histories were each reused across five paired scenarios. Training=400, validation=200, test=400, p=50. Before test the process has shared block directions and stay probability .9. Abrupt rotation permutes coordinates of both state matrices; gradual rotation uses convex combinations over 400 test observations; fast-switch changes stay probability to .55; collapsed-states replaces both matrices by their average. Convex combinations preserve positive definiteness and unit diagonal. Models stay frozen to expose transfer failure.

![drift.png](results/drift.png)

| Scenario | Selected | Pooled MENS | Pooled linear | EWMA |
|---|---|---|---|---|
| abrupt_rotation | 0.6283 | 0.8157 | 0.7973 | 0.7101 |
| collapsed_states | 0.3532 | 0.1954 | 0.2554 | 0.6288 |
| fast_switch | 0.3825 | 0.3534 | 0.3774 | 0.7016 |
| gradual_rotation | 0.4208 | 0.5395 | 0.5401 | 0.7190 |
| stable | 0.2701 | 0.3535 | 0.3780 | 0.6933 |

The stable case favors separation. Rotation increases error substantially, although relative performance can still favor separation over a stale pooled matrix. Fast switching and collapsed states expose failure: stable-history selection does not adapt when the mechanism changes. The relatively poor fixed EWMA benchmark is not evidence against all adaptive methods; its effective sample size is small relative to p, and its tuning was not optimized.

Simulation confidence intervals use paired differences across 40 independent histories within each scenario. Scenarios share histories and are not independent datasets. Exact intervals and every replication are provided in drift_paired.csv and drift.csv; intervals are descriptive and unadjusted for multiplicity.


# 8. Real-data design

Data are the public Kenneth French 49 industry daily value-weighted portfolio returns [4]. Industry membership is formed using SIC classifications at the annual June construction date. We use all 49 columns, not selected winners, and preserve the downloaded September 2026 CRSP-vintage archive with a checksum. The analysis is retrospective: historical database revisions prevent a strict point-in-time-vintage backtest.

The cleaned panel contains 4780 observations from 2007-01-03 to 2025-12-31, after restricting to 2007–2025. Missing sentinels -99.99 and -999 are treated as missing; 0 rows in this date range required removal. Percentage returns are converted to decimals. The source includes both value- and equal-weighted tables; only the first, explicitly value-weighted daily table is parsed.

Testing starts on 2010-01-04 and ends on 2025-12-31. Each origin takes the preceding 630 observations: 504 for fitting and 126 for validation. The next 63 observations form a nonoverlapping test block; the last block is shorter if necessary. This gives 64 origins and 4024 scored trading days. Refitting at the next origin can use earlier completed test observations because they are then in the past.

The primary outcome is per-dimension one-step log-determinant-plus-quadratic score on a training-fitted normal-score scale. All methods within a fold use identical transformed outcomes. A negative score is legitimate because log determinants can be negative. We do not infer observed state accuracy, raw covariance error, Sharpe ratio, transaction-cost performance, or tradable profitability from this score.

Uncertainty is summarized by a circular moving-block bootstrap of paired daily loss differences, 2,000 resamples, primary block length 20 trading days, with lengths 5 and 63 as sensitivity checks. This retains short-range dependence but is not a theorem for the nonstationary 16-year panel. Annual and fold-level outputs should be examined with the aggregate estimate. Intervals are unadjusted across comparisons.

This is a single retrospective economic dataset family, with 49 diversified industry portfolios rather than individual stocks. It does not validate intraday behavior at 5, 15 or 30 minutes. No observed test result was used to retune the chosen state count, PCA dimensions, penalty, validation length, EWMA decay or stability floor.


# 9. Real-data findings

![real_cumulative.png](results/real_cumulative.png)

Figure: cumulative daily score differences relative to pooled linear shrinkage. Downward movement favors the plotted method. Score differences, rather than portfolio wealth, are accumulated.

| Comparator | Selected minus comparator | 95% block interval |
|---|---|---|
| EWMA | -0.40326 | [-0.52150, -0.31162] |
| PCA10 | -0.09239 | [-0.12276, -0.06647] |
| PCdiagAll | 0.00002 | [-0.00225, 0.00234] |
| PooledLinear | -0.03795 | [-0.04954, -0.02599] |
| PooledMENS | -0.01424 | [-0.02255, -0.00568] |
| PooledSample | -0.05183 | [-0.06542, -0.03837] |
| SelectedLinear | -0.01764 | [-0.02258, -0.01279] |

Selected HMM–MENS improves the mean score over pooled MENS by 0.01425 and pooled linear shrinkage by 0.03795; the primary paired intervals exclude zero. It is essentially tied with fixed PCdiagAll (difference 0.000015; interval crosses zero). Thus this dataset supports the grouped estimator relative to pooling, but does not demonstrate an incremental benefit from representation selection. Negative differences favor the selected method.

There were 128 candidate fits, of which 128 met the stopping criterion; 0 candidate fits used the small-group fallback. Selected counts were {'PCdiagAll': 54, 'PCA10': 10}. Nonconverged fits, if any, remain in the reported protocol rather than being silently removed. Diagnostics give dates and group counts for every origin.

Annual results are heterogeneous: selected HMM–MENS loses to pooled MENS in 2012–2014 and 2021. It wins in 12 of 16 calendar years, with a particularly large score reduction in 2020. These are descriptive annual comparisons, not additional independent significance tests. Aggregate improvement does not establish a true two-state market mechanism or universal dominance.


# 10. What is complete, and what is not established

| Delivered / established | Not established |
|---|---|
| Executable estimation, selection and causal evaluation | Global optimization of HMM likelihood |
| 200 fresh paired stress scenarios; rolling real-data evaluation | Uniform dominance across data-generating processes |
| Direct proofs of three finite-dimensional statements | Consistency of MENS on estimated HMM groups |
| Counterexample for the supplied v1 formulation | A repaired general MENS asymptotic theorem |
| Archived author-code and numerical checks | Reproduction of every branch of the author estimator |
| Public-data provenance, fixed protocol, complete losses | A point-in-time trading backtest or intraday validation |

Estimated-group selection is the central theoretical obstacle: assigning observations using their own values changes the within-group distribution. A classifier trained on a separate sample still selects new observations by their values and therefore does not automatically restore iid Gaussian-copula groups. Small classification error alone is insufficient without control of the effect of selection on matrix estimation.

The two-state assumption, Gaussian emissions on a mixture of rank-transformed observations, diagonal state covariance in a global PCA basis, and fixed conditional means can all be misspecified. Training smoothing is permitted for retrospective training assignments; future smoothing is not permitted for test prediction. A very high fitted posterior probability is model confidence, not externally calibrated correctness.

The data support a conditional research conclusion: separation is useful when stable, distinguishable structures exist and the sample penalty does not overwhelm the benefit; pooling can win under regime collapse and in real applications. A future safeguard could allow validation to choose pooling as well as a representation, but adding it after examining these results would be a new protocol requiring new evaluation data.

Before a top-tier submission: implement and compare a published shrinkage-HMM competitor and dynamic correlation/factor baselines; establish or carefully replace the estimated-group theory; obtain genuinely independent datasets or a forward holdout; and verify novelty against a systematic literature review. These are material research gaps, not wording changes. The present report is a complete reproducible study of the stated protocol, not a certification that these remaining goals have been achieved.


# 11. Reproducibility and references

Run pip install -r requirements.txt; then python verify_project.py; python complete_experiments.py; python analyze.py; python build_report.py. The two computation stages can be run separately with --part simulation or --part real. Computation uses one BLAS thread for reproducibility. Seeds, fixed parameters and scope are in protocol.json; installed versions are in environment.json. Rebuilding tables and the Word document from supplied results does not require rerunning HMM fitting.

The data archive and cleaned panel are included. download_data.py reacquires the source, but public historical data can be revised; the bundled bytes and SHA256 identify this run. SHA256SUMS.json records code and data hashes. Run verify_manifest.py before changing files. Prior validation results and prior evidence archives are separately identified; they are not presented as new computations.

Fresh component checks include independent principal-value kernel integration, PAV and rank invariance, SPD and normalization checks, exhaustive HMM path comparisons, direct-inverse score verification, and numerical instances of the three proved bounds. Numerical checks cannot prove an asymptotic theorem. The long-run records include all converged and nonconverged fits and fallback events.

## References

[1] Fiecas, M., Franke, J., von Sachs, R., and Tadjuidje Kamgaing, J. (2017). Shrinkage Estimation for Multivariate Hidden Markov Models. Journal of the American Statistical Association 112(517), 424–435. doi:10.1080/01621459.2016.1148608. Publisher/author-repository abstract inspected; no claim of full algorithm reproduction. https://wrap.warwick.ac.uk/id/eprint/79112/

[2] Ledoit, O. and Wolf, M. (2012). Nonlinear shrinkage estimation of large-dimensional covariance matrices. Annals of Statistics 40(2), 1024–1060. doi:10.1214/12-AOS989. https://arxiv.org/abs/1207.5322

[3] Karamikabir and Arashi (2026). MENS: Nonlinear Shrinkage Estimation in Nonparanormal Models for Financial Applications. User-supplied arXiv:2607.19825v1; audited source SHA256 64c7e74c3a46d2dbef5b2fdb00749701043f01bc8e4df8130414e6e16c6ec15a. Conclusions about the source refer to this version only. Author R reference: https://github.com/M-Arashi/Shrinkage/tree/main/MENS

[4] Kenneth R. French Data Library. 49 Industry Portfolios, daily value-weighted returns. Accessed 29 November 2026, September 2026 CRSP vintage. https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_49_ind_port.html ; source archive URL and checksum in data/provenance.json.

[5] Rabiner, L. R. (1989). A Tutorial on Hidden Markov Models and Selected Applications in Speech Recognition. Proceedings of the IEEE 77(2), 257–286. Used for standard filtering/forward–backward identities; prior exact-path checks are archived.
