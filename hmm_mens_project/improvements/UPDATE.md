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
