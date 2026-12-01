from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent;O=P/'results'
a=pd.read_csv(O/'drift.csv');summ=a.groupby(['scenario','method']).relative_error.agg(['mean','std','count']);summ['se']=summ['std']/np.sqrt(summ['count']);summ.to_csv(O/'drift_summary.csv');rows=[]
for sc,g in a.groupby('scenario'):
 v=g.pivot(index='rep',columns='method',values='relative_error')
 for b in v.columns.drop('SelectedMENS'):
  d=v.SelectedMENS-v[b];se=d.std()/np.sqrt(len(d));margin=t.ppf(.975,len(d)-1)*se;rows.append(dict(scenario=sc,baseline=b,difference=d.mean(),lower=d.mean()-margin,upper=d.mean()+margin))
pd.DataFrame(rows).to_csv(O/'drift_paired.csv',index=False)
f=pd.read_csv(O/'real_daily.csv');v=f.pivot(index='date',columns='method',values='qlike');v.mean().sort_values().to_csv(O/'real_summary.csv');v.groupby(pd.to_datetime(v.index).year).mean().to_csv(O/'real_annual.csv');rows=[]
for b in v.columns.drop('SelectedMENS'):
 d=(v.SelectedMENS-v[b]).values;n=len(d)
 for block in [5,20,63]:
  rng=np.random.default_rng(72400+block);means=[]
  for j in range(2000):
   starts=rng.integers(n,size=int(np.ceil(n/block)));idx=((starts[:,None]+np.arange(block))%n).ravel()[:n];means.append(d[idx].mean())
  lo,hi=np.quantile(means,[.025,.975]);rows.append(dict(baseline=b,block=block,difference=d.mean(),lower=lo,upper=hi,days=n))
pd.DataFrame(rows).to_csv(O/'real_paired_bootstrap.csv',index=False)
fig,ax=plt.subplots(figsize=(9,4.5));summ['mean'].unstack()[['SelectedMENS','PooledMENS','PooledLinear','EWMA']].plot.bar(ax=ax);ax.set_ylabel('Mean relative Frobenius error (lower is better)');ax.set_xlabel('');ax.tick_params(axis='x',rotation=15);fig.tight_layout();fig.savefig(O/'drift.png',dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(9,4.5));(v.sub(v.PooledLinear,axis=0)).cumsum()[['SelectedMENS','PooledMENS','EWMA','SelectedLinear']].set_axis(pd.to_datetime(v.index)).plot(ax=ax);ax.axhline(0,color='black',linewidth=.7);ax.set_ylabel('Cumulative score difference vs pooled linear');ax.set_xlabel('');fig.tight_layout();fig.savefig(O/'real_cumulative.png',dpi=180);plt.close(fig)
diag=pd.read_csv(O/'real_diagnostics.csv');sim=pd.read_csv(O/'drift_diagnostics.csv');summary=dict(simulation_replications=40,simulation_scenarios=5,simulation_fits=len(sim),simulation_converged=int(sim.converged.sum()),real_fits=len(diag),real_converged=int(diag.converged.sum()),real_fallback=int(diag.fallback.sum()),real_folds=diag.fold.nunique(),real_days=len(v),real_start=v.index[0],real_end=v.index[-1],real_selected=diag.loc[diag.selected].model.value_counts().to_dict(),causal_future_perturbation_checks=len(diag),unadjusted_intervals=True)
(O/'completion.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));print(summ['mean'].unstack().round(4));print(v.mean().sort_values());print(pd.DataFrame(rows).query('block==20').to_string(index=False))
