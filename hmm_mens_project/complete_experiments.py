"""Prospective causal extension; run from any working directory. See protocol.json."""
from pathlib import Path
import json,zipfile,io,hashlib,platform,argparse
import numpy as np,pandas as pd
from scipy.special import ndtr
from scipy.stats import t
from scipy.linalg import solve_triangular
from threadpoolctl import threadpool_limits
import select_trial as s
import run_experiment as r
import run_hmm_experiment as h
P=Path(__file__).parent; O=P/'results';O.mkdir(exist_ok=True)

def fit(x,seed):
 # Generalize previous p=50 protocol to observed p; no synthetic extra variable.
 z=r.normal_scores(x);ev,v=np.linalg.eigh(z.T@z/len(z));pooled={k:r.correlation(a) for k,a in r.all_estimators(z)[0].items()};mods={}
 for name,q in [('PCA10',min(10,x.shape[1])),('PCdiagAll',x.shape[1])]:
  B=v[:,-q:]/np.sqrt(np.maximum(ev[-q:],1e-10));up=h.update_covariance
  try:
   if name=='PCdiagAll':h.update_covariance=s.old.diag_update
   m=h.fit_hmm(z@B,max_iter=200,seed=seed)
  finally:h.update_covariance=up
  labels=m['posterior'].argmax(1);counts=np.bincount(labels,minlength=2);fallback=counts.min()<=x.shape[1]
  group=[pooled,pooled] if fallback else [{k:r.correlation(a) for k,a in r.all_estimators(r.normal_scores(x[labels==i]))[0].items()} for i in (0,1)]
  _,post=s.old.filtering(z@B,m)
  mods[name]=dict(fit=m,B=B,C=np.array([a['MENS'] for a in group]),linear=np.array([a['Linear scores'] for a in group]),prior=post[-1]@m['transition'],fallback=bool(fallback),min_group=int(counts.min()))
 return mods,pooled

def forecasts(train,val,test,seed):
 mods,pool=fit(train,seed);zv=s.old.transform(train,val);zt=s.old.transform(train,test);scores={};end={};out={}
 for name,m in mods.items():
  pr,_,end[name]=s.predict(zv,m,m['prior']);scores[name]=s.validation_scores(zv,pr,m['C'])[0]
 selected=min(scores,key=scores.get)
 for name,m in mods.items():
  pr,post,_=s.predict(zt,m,end[name]);out[name]=np.einsum('tk,kij->tij',pr,m['C'])
  if name==selected:out['SelectedLinear']=np.einsum('tk,kij->tij',pr,m['linear'])
  changed=zt.copy();changed[len(zt)//2:]+=7
  pr2,_,_=s.predict(changed,m,end[name]);np.testing.assert_allclose(pr[:len(zt)//2],pr2[:len(zt)//2],atol=1e-12)
 out['SelectedMENS']=out[selected]
 for est in ['MENS','Linear scores','Sample scores']:out['Pooled'+est.split()[0]]=np.repeat(pool[est][None],len(test),axis=0)
 # Dynamic comparator in the same train-fitted rank coordinates; update after scoring only.
 V=r.normal_scores(train).T@r.normal_scores(train)/len(train)
 for y in zv:V=.97*V+.03*np.outer(y,y)
 ew=[]
 for y in zt:
  ew.append(r.correlation(.95*V+.05*np.eye(len(y))));V=.97*V+.03*np.outer(y,y)
 out['EWMA']=np.array(ew)
 diag=[dict(model=k,selected=k==selected,validation_score=scores[k],converged=v['fit']['converged'],iterations=v['fit']['iterations'],fallback=v['fallback'],min_group=v['min_group']) for k,v in mods.items()]
 return out,zt,diag

def losses(z,M):
 a=[]
 for y,C in zip(z,M):
  L=np.linalg.cholesky(C);v=solve_triangular(L,y,lower=True);a.append((2*np.log(np.diag(L)).sum()+v@v)/len(y))
 return np.array(a)

def simulation(reps=40):
 records=[];diagnostics=[]
 for rep in range(reps):
  rng=np.random.default_rng(731000+rep);R=r.true_correlations(50,'block');perm=rng.permutation(50);Q=R[:,perm][:,:,perm];noise=rng.normal(size=(1000,50));u=rng.random(1000);states=np.zeros(1000,int)
  for i in range(1,1000):states[i]=states[i-1] if u[i]<.9 else 1-states[i-1]
  base=np.array([np.linalg.cholesky(R[k])@e for k,e in zip(states,noise)]);x=t.ppf(np.clip(ndtr(base),1e-12,1-1e-12),5)
  # Fit once on the identical past across all stress conditions.
  mods,pool=fit(x[:400],731000+rep);zv=s.old.transform(x[:400],x[400:600]);ends={};vs={}
  for name,m in mods.items():
   pr,_,ends[name]=s.predict(zv,m,m['prior']);vs[name]=s.validation_scores(zv,pr,m['C'])[0]
   diagnostics.append(dict(rep=rep,model=name,converged=m['fit']['converged'],fallback=m['fallback'],min_group=m['min_group']))
  selected=min(vs,key=vs.get)
  for scenario in ['stable','abrupt_rotation','gradual_rotation','fast_switch','collapsed_states']:
   st=states.copy()
   if scenario=='fast_switch':
    for i in range(600,1000):st[i]=st[i-1] if u[i]<.55 else 1-st[i-1]
   target=[]
   for j,k in enumerate(st[600:]):
    w=1 if scenario=='abrupt_rotation' else (j/399 if scenario=='gradual_rotation' else 0)
    C=(1-w)*R[k]+w*Q[k]
    if scenario=='collapsed_states':C=R.mean(0)
    target.append(C)
   target=np.array(target);yy=np.array([np.linalg.cholesky(C)@e for C,e in zip(target,noise[600:])]);xt=t.ppf(np.clip(ndtr(yy),1e-12,1-1e-12),5);zt=s.old.transform(x[:400],xt);out={}
   for name,m in mods.items():
    pr,_,_=s.predict(zt,m,ends[name]);out[name]=np.einsum('tk,kij->tij',pr,m['C'])
   out['SelectedMENS']=out[selected]
   for key in ['MENS','Linear scores']:out['Pooled'+key.split()[0]]=np.repeat(pool[key][None],400,axis=0)
   V=r.normal_scores(x[:400]);V=V.T@V/400
   for y in zv:V=.97*V+.03*np.outer(y,y)
   ew=[]
   for y in zt:ew.append(r.correlation(.95*V+.05*np.eye(50)));V=.97*V+.03*np.outer(y,y)
   out['EWMA']=np.array(ew)
   for name,M in out.items():
    err=np.linalg.norm(M-target,axis=(1,2))/np.linalg.norm(target,axis=(1,2));records.append(dict(rep=rep,scenario=scenario,method=name,relative_error=err.mean(),qlike=losses(zt,M).mean(),selected=selected))
  pd.DataFrame(records).to_csv(O/'drift.csv',index=False);pd.DataFrame(diagnostics).to_csv(O/'drift_diagnostics.csv',index=False)
  print('simulation',rep+1,flush=True)

def realdata():
 raw=(P/'data/french49.zip').read_bytes();f=zipfile.ZipFile(io.BytesIO(raw));lines=f.read(f.namelist()[0]).decode().splitlines();start=next(i for i,l in enumerate(lines) if l.startswith(',Agric'));end=start+1
 while end<len(lines) and lines[end][:8].isdigit():end+=1
 df=pd.read_csv(io.StringIO('\n'.join(lines[start:end])),index_col=0);df.index=pd.to_datetime(df.index.astype(str));df=df.loc['2007-01-01':'2025-12-31'];missing=int(df.isin([-99.99,-999]).any(axis=1).sum());df=df.replace([-99.99,-999],np.nan).dropna()/100;df.to_csv(P/'data/industry49_2007_2025.csv')
 (P/'data/provenance.json').write_text(json.dumps(dict(url='https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_daily_CSV.zip',sha256=hashlib.sha256(raw).hexdigest(),header=lines[0],access_date='2026-11-29',first=str(df.index[0].date()),last=str(df.index[-1].date()),rows=len(df),columns=49,removed_missing_rows=missing,weighting='value weighted',units='decimal returns',vintage_caveat='Retrospective revised database, not point-in-time vintage.'),indent=2))
 allrows=[];diagnostics=[];first=int(np.searchsorted(df.index,pd.Timestamp('2010-01-01')))
 for fold,pos in enumerate(range(first,len(df),63)):
  past=df.iloc[pos-630:pos];test=df.iloc[pos:pos+63];train=past.iloc[:504];val=past.iloc[504:];out,z,diag=forecasts(train.values,val.values,test.values,991000+fold)
  for d in diag:diagnostics.append(d|dict(fold=fold,first_test=str(test.index[0].date()),last_train=str(train.index[-1].date()),last_validation=str(val.index[-1].date())))
  for name,M in out.items():
   for date,l in zip(test.index,losses(z,M)):allrows.append(dict(date=str(date.date()),fold=fold,method=name,qlike=l))
  pd.DataFrame(allrows).to_csv(O/'real_daily.csv',index=False);pd.DataFrame(diagnostics).to_csv(O/'real_diagnostics.csv',index=False);print('real',fold+1,str(test.index[-1].date()),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--part',choices=['simulation','real','all'],default='all');args=parser.parse_args()
 with threadpool_limits(limits=1):
  if args.part in ['simulation','all']:simulation()
  if args.part in ['real','all']:realdata()
