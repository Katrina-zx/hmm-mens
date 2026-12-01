from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent;O=P/'results'
x=pd.read_csv(O/'sim.csv');a=x[x.segment=='all'];summary=x.groupby(['scenario','segment','method'])[['relative_error','qlike']].mean();summary.to_csv(O/'sim_summary.csv');rows=[]
for (scenario,segment),g in x.groupby(['scenario','segment']):
 v=g.pivot(index='rep',columns='method',values='relative_error')
 for name in ['FrozenGate','RollingGate','EWMAselected']:
  delta=v[name]-v.OriginalSelector;err=t.ppf(.975,39)*delta.std()/np.sqrt(40);rows.append(dict(scenario=scenario,segment=segment,method=name,difference=delta.mean(),lower=delta.mean()-err,upper=delta.mean()+err,replications=len(delta)))
pd.DataFrame(rows).to_csv(O/'paired_sim.csv',index=False)
f=pd.read_csv(O/'real2026.csv');v=f.pivot(index='date',columns='method',values='qlike');v.mean().sort_values().to_csv(O/'real_summary.csv');rows=[]
for name in v.columns.drop('RollingGate'):
 d=(v.RollingGate-v[name]).values;n=len(d)
 for block in [5,20,63]:
  rng=np.random.default_rng(992300+block);m=[]
  for _ in range(2000):
   ix=((rng.integers(n,size=int(np.ceil(n/block)))[:,None]+np.arange(block))%n).ravel()[:n];m.append(d[ix].mean())
  lo,hi=np.quantile(m,[.025,.975]);rows.append(dict(comparator=name,block=block,difference=d.mean(),lower=lo,upper=hi))
pd.DataFrame(rows).to_csv(O/'paired_real.csv',index=False)
fig,ax=plt.subplots(figsize=(9,4.5));q=a.groupby(['scenario','method']).relative_error.mean().unstack();q[['OriginalSelector','FrozenGate','RollingGate','EWMAselected','PooledMENS']].plot.bar(ax=ax);ax.set_ylabel('Relative Frobenius error (lower is better)');ax.set_xlabel('');ax.tick_params(axis='x',rotation=12);ax.legend(fontsize=8);fig.tight_layout();fig.savefig(O/'improvement.png',dpi=170);plt.close(fig)
sel=pd.read_csv(O/'selection.csv');sel.groupby('scenario')[['PooledMENS','PooledLinear','EWMAselected','PCdiagAll','PCA10']].mean().to_csv(O/'rolling_allocation.csv')
diag=pd.read_csv(O/'sim_diagnostics.csv');rd=pd.read_csv(O/'real_diagnostics.csv');out=dict(sim_fits=len(diag),sim_converged=int(diag.converged.sum()),real_fits=len(rd),real_converged=int(rd.converged.sum()),real_days=len(v),real_start=v.index[0],real_end=v.index[-1],real_folds=rd.fold.nunique(),future_checks=(200+rd.fold.nunique())*8,simulations=200)
# Exact risk decomposition and worst-case lower bound, with independent dense matrices.
rng=np.random.default_rng(456)
for _ in range(100):
 A=rng.normal(size=(5,5));B=rng.normal(size=(5,5));M=rng.normal(size=(5,5));Q0=A@A.T;Q1=B@B.T
 lhs=(np.linalg.norm(M-Q0)**2+np.linalg.norm(M-Q1)**2)/2;rhs=np.linalg.norm(M-(Q0+Q1)/2)**2+np.linalg.norm(Q0-Q1)**2/4;np.testing.assert_allclose(lhs,rhs,rtol=1e-12)
out['independent_lower_bound_checks']=100;(O/'checks.json').write_text(json.dumps(out,indent=2));print(q.round(4).to_string());print(v.mean().sort_values().to_string());print(pd.DataFrame(rows).query('block==20').to_string(index=False));print(json.dumps(out))
