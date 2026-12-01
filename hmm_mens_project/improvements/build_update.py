from pathlib import Path
import json
import pandas as pd
from docx import Document
from docx.shared import Inches,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
P=Path(__file__).parent;O=P/'results';d=Document(P/'Baseline_Report.docx');body=d._element.body;old=[e for e in body if e.tag!=qn('w:sectPr')];text=[]
meta=json.loads((O/'checks.json').read_text());sim=pd.read_csv(O/'sim_summary.csv').query("segment=='all'").pivot(index='scenario',columns='method',values='relative_error');ci=pd.read_csv(O/'paired_sim.csv').query("segment=='all' and method=='RollingGate'");real=pd.read_csv(O/'real_summary.csv',index_col=0).iloc[:,0];rc=pd.read_csv(O/'paired_real.csv').query('block==20')
def p(s):d.add_paragraph(s);text.append(s+'\n')
def page(s,first=False):
 a=d.add_heading(s,1);a.paragraph_format.page_break_before=not first;text.append('# '+s+'\n')
def h(s):d.add_heading(s,2);text.append('## '+s+'\n')
def table(headers,rows):
 t=d.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
 for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
 for row in rows:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for row in t.rows:
  row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
  for c in row.cells:
   for a in c.paragraphs:
    a.paragraph_format.space_after=Pt(3)
    for r in a.runs:r.font.size=Pt(9)
 t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
 text.append('| '+' | '.join(headers)+' |\n|'+'---|'*len(headers)+'\n'+'\n'.join('| '+' | '.join(map(str,r))+' |' for r in rows)+'\n')
page('第二阶段改进：允许合并，并根据新表现更新选择',True)
p('2026年11月29日 · 本次更新置于前四页；后附第一阶段完整报告，保留原始结果供对照。')
p('上次发现：规律稳定时，HMM 分组有帮助；两个状态合并或切换加快时，强行维持原来的分组可能有害。本轮不只调 HMM 参数，而是给方法一个退路：必要时使用合并估计，并允许根据已经发生的预测表现改变选择。')
table(['版本','实际做法'],[['原选择器','验证集只在两个 HMM 中选一个，测试期不改变选择。'],['FrozenGate','验证集还可以选择合并 MENS、合并线性收缩、调参后的 EWMA；之后固定。'],['RollingGate','在同一候选集合中，根据最近100次已发生的预测损失更新选择。当前结果只能用于下一次选择。'],['更强的 EWMA 对照','验证集从6组预先指定的衰减/稳定化参数中选择；不读取测试结果调参。']])
p('新模拟使用全新种子：40段历史×5种情景，共200个情景测试。旧真实数据已用于发现问题，本轮没有将其重新包装成独立验证；新增2026年此前未评分的时间段。')
table(['情景','原方法误差','滚动选择误差','相对变化'],[[k,f'{row.OriginalSelector:.4f}',f'{row.RollingGate:.4f}',f'{(row.RollingGate/row.OriginalSelector-1)*100:+.1f}%'] for k,row in sim.iterrows()])
p('四种变化情景的误差降低约6%–40%，但稳定情景增加约1.1%；对应成对区间均未跨零。不同情景共用训练历史，不能把200个情景当作200个彼此独立的重复实验。单纯增加候选而不更新选择，在这些模拟中没有改变原来的选择。')
p(f'新增真实测试覆盖 {meta["real_start"]} 至 {meta["real_end"]}，共 {meta["real_days"]} 个交易日。三个验证段都选择 EWMA，滚动方案也始终选择它，平均分数0.7075，优于原HMM方案0.9453。这里改善来自允许使用更强的替代方法，不是HMM本身变强；也没有证明滚动切换相对一次性选择的额外收益。')
page('A. Fresh simulations and adaptation costs')
p('The design was fixed before the new results: seeds867100–867139, p50, train400/validation200/test400. Each training history is reused across stable, abrupt coordinate permutation, gradual permutation interpolation, stay-probability change .9→.55, and collapsed-state scenarios. All covariance targets and marginal distributions match the preceding stress definitions. The new selector has no access to the change time or state labels.')
d.add_picture(str(O/'improvement.png'),width=Inches(6.65))
table(['Scenario','Rolling minus original','Paired 95% interval'],[[r.scenario,f'{r.difference:.5f}',f'[{r.lower:.5f}, {r.upper:.5f}]'] for r in ci.itertuples()])
p('The primary simulation metric is mean relative Frobenius error against realized-state latent correlation. Selection instead uses a common-dimensional predictive QLIKE score. These objectives are related but not identical. Paired intervals use independent histories as the replication unit, with no multiplicity adjustment. First100 and last100 segments are supplied to distinguish immediate shock costs from later adaptation.')
p('The frozen gate can select pooling only if validation already favors it. It cannot foresee an unannounced test-period collapse. The rolling gate can respond after observing consequences of a change. The validation-tuned EWMA comparator is important: improvement over the old weak fixed EWMA is not by itself evidence of a novel algorithmic advantage. All eight methods and every replication are retained.')
page('B. Previously unscored 2026 time holdout')
p('This extension uses the same preserved French49 September2026 archive, but only dates after the first report’s 2025-12-31 test cutoff. At each origin, training504/validation126 precede a nonoverlapping test block of at most63 trading days. Both candidates, pooled estimators and EWMA parameters are fitted/selected using only past observations. Rolling loss histories reset to the last100 validation observations in each new coordinate system.')
table(['Method','Mean one-step QLIKE'],[[k,f'{v:.6f}'] for k,v in real.items()])
table(['Comparator','Rolling minus comparator','95% block20 interval'],[[r.comparator,f'{r.difference:.6f}',f'[{r.lower:.6f}, {r.upper:.6f}]'] for r in rc.itertuples()])
p('All three validation segments chose EWMAselected; RollingGate also chose it on all187 test days. Consequently all three forecast sequences coincide exactly, giving zero paired differences. The gain over the original HMM selector therefore comes from including a stronger alternative, not incremental rolling adaptation or improved HMM estimation. Block-bootstrap intervals use2000 resamples; lengths5 and63 are sensitivity analyses. This short holdout cannot establish long-run superiority or profitability.')
p(f'The new run fitted {meta["sim_fits"]} simulation HMM candidates and {meta["real_fits"]} real-data candidates; {meta["sim_converged"]} and {meta["real_converged"]} respectively met the stopping rule. For all eight forecast outputs, replacing later test observations preserved earlier predictions: {meta["future_checks"]} comparisons passed. These checks establish the implemented causal ordering, not the accuracy of the model assumptions.')
p('This holdout is genuinely new to the project’s scoring procedure, but is not an independent asset universe or a point-in-time historical database. The method was designed after seeing prior failure cases. No further parameter changes were made after inspecting this holdout. Future tuning must be separated from future confirmatory evaluation.')
page('C. A limit on what adaptation can guarantee')
h('Proposition: an unforeseen change cannot be perfectly anticipated')
p('Consider two data-generating worlds with identical distributions of all observations available before a forecast. Their next conditional second-moment targets are distinct symmetric matrices Q0 and Q1. Any causal estimator M has the same distribution in both worlds at this time. Assume finite squared Frobenius risk. Then the larger of its two risks is at least ||Q0-Q1||_F²/4.')
p('Proof. For every realized M, the average of ||M-Q0||_F² and ||M-Q1||_F² equals ||M-(Q0+Q1)/2||_F² + ||Q0-Q1||_F²/4. Take expectation under the shared history law and drop the nonnegative first term. The maximum of the two risks is no smaller than their average. The identity holds even if M uses independent randomization.')
p('This elementary bound does not establish that RollingGate is optimal. It explains why a once-selected model cannot be guaranteed to avoid the first error after a completely unforeseen change. Adaptation can reduce subsequent errors, at the cost of finite-window noise and delayed switching. No universal dynamic regret bound or estimated-group MENS consistency theorem is claimed.')
h('Interpretation and reproducibility')
p('The concrete improvement is to let the procedure decline regime separation and to monitor completed forecast losses. The new benchmark tunes EWMA on validation, giving a materially stronger comparison. These are testable modifications rather than a claim that every theoretical gap has been closed. Published shrinkage-HMM implementations and broader dynamic-factor competitors remain distinct unfinished comparisons.')
p('Run python improvements/improve.py, then python improvements/analyze_improvements.py, then python improvements/build_update.py from the project root. Existing numerical dependencies suffice. The update builder starts from its preserved Baseline_Report.docx, so rerunning it does not duplicate these pages. Updated results, allocations, checks and protocol are in improvements/results and improvements/protocol.json.')
p('For the first-stage definitions, assumptions, complete rank-lemma counterexample, historical simulations and2010–2025 results, see the following preserved baseline report. The new stage has fresh simulation and time-holdout evidence; it does not retroactively convert the earlier exploratory design into a preregistered study.')
# New material and the baseline separator move to the beginning; relationships remain in one document.
a=d.add_paragraph('第一阶段报告：原始实验与理论核验（保留供对照）');a.paragraph_format.page_break_before=True
new=[e for e in body if e.tag!=qn('w:sectPr') and e not in old]
for i,e in enumerate(new):body.remove(e);body.insert(i,e)
d.save(P.parent/'HMM_MENS_Complete_Report.docx');(P/'UPDATE.md').write_text('\n'.join(text));(P.parent/'REPORT.md').write_text('\n'.join(text)+'\n\n# Preserved baseline study\n\n'+(P/'BASELINE_REPORT.md').read_text());print('Updated report saved')
