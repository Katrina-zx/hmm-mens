from pathlib import Path
import sys,json,zipfile,io
import numpy as np,pandas as pd
from scipy.special import ndtr
from scipy.stats import t
from threadpoolctl import threadpool_limits
P=Path(__file__).parent;sys.path.insert(0,str(P.parent));import complete_experiments as c
s=c.s;r=c.r;O=P/'results'
ORDER=['PooledMENS','PooledLinear','EWMAselected','PCdiagAll','PCA10']

def prepare(train,val,seed):
 mods,pool=c.fit(train,seed);zv=s.old.transform(train,val);hist={};ends={}
 for name,m in mods.items():
  pr,_,ends[name]=s.predict(zv,m,m['prior']);hist[name]=c.losses(zv,np.einsum('tk,kij->tij',pr,m['C']))
 for name,key in [('PooledMENS','MENS'),('PooledLinear','Linear scores')]:hist[name]=c.losses(zv,np.repeat(pool[key][None],len(val),0))
 z=r.normal_scores(train);V=z.T@z/len(z);ew={};eh={}
 for lam in [.97,.99,.995]:
  for shrink in [.05,.2]:
   W=V.copy();M=[]
   for y in zv:M.append(r.correlation((1-shrink)*W+shrink*np.eye(len(y))));W=lam*W+(1-lam)*np.outer(y,y)
   key=(lam,shrink);ew[key]=W;eh[key]=c.losses(zv,np.array(M))
 choice=min(eh,key=lambda k:eh[k].mean());hist['EWMAselected']=eh[choice];baseline=min(mods,key=lambda k:hist[k].mean());frozen=min(ORDER,key=lambda k:hist[k].mean())
 return dict(mods=mods,pool=pool,ends=ends,hist=hist,ew=ew[choice],choice=choice,baseline=baseline,frozen=frozen,train=train)

def predict(pre,test,check=False):
 z=s.old.transform(pre['train'],test);out={}
 for name,m in pre['mods'].items():
  pr,_,_=s.predict(z,m,pre['ends'][name]);out[name]=np.einsum('tk,kij->tij',pr,m['C'])
 for name,key in [('PooledMENS','MENS'),('PooledLinear','Linear scores')]:out[name]=np.repeat(pre['pool'][key][None],len(test),0)
 lam,shrink=pre['choice'];W=pre['ew'].copy();M=[]
 for y in z:M.append(r.correlation((1-shrink)*W+shrink*np.eye(len(y))));W=lam*W+(1-lam)*np.outer(y,y)
 out['EWMAselected']=np.array(M);loss={name:c.losses(z,M) for name,M in out.items()};history={k:list(pre['hist'][k]) for k in ORDER};selected=[];mat=[]
 for i in range(len(test)):
  name=min(ORDER,key=lambda k:np.mean(history[k][-100:]));selected.append(name);mat.append(out[name][i])
  for k in ORDER:history[k].append(loss[k][i])
 out['RollingGate']=np.array(mat);out['FrozenGate']=out[pre['frozen']];out['OriginalSelector']=out[pre['baseline']]
 if check:
  altered=test.copy();n=len(test)//2;altered[n:]+=3;out2,_,_=predict(pre,altered,False)
  for name in out:np.testing.assert_allclose(out[name][:n],out2[name][:n],atol=1e-12)
 return out,z,selected

def sims():
 rows=[];diag=[];switch=[]
 for rep in range(40):
  rng=np.random.default_rng(867100+rep);R=r.true_correlations(50,'block');perm=rng.permutation(50);Q=R[:,perm][:,:,perm];e=rng.normal(size=(1000,50));u=rng.random(1000);st=np.zeros(1000,int)
  for i in range(1,1000):st[i]=st[i-1] if u[i]<.9 else 1-st[i-1]
  y=np.array([np.linalg.cholesky(R[k])@v for k,v in zip(st,e)]);x=t.ppf(np.clip(ndtr(y),1e-12,1-1e-12),5);pre=prepare(x[:400],x[400:600],867100+rep)
  for k,m in pre['mods'].items():diag.append(dict(rep=rep,model=k,converged=m['fit']['converged'],fallback=m['fallback']))
  for scenario in ['stable','abrupt_rotation','gradual_rotation','fast_switch','collapsed_states']:
   state=st.copy()
   if scenario=='fast_switch':
    for i in range(600,1000):state[i]=state[i-1] if u[i]<.55 else 1-state[i-1]
   target=[]
   for j,k in enumerate(state[600:]):
    w=1 if scenario=='abrupt_rotation' else (j/399 if scenario=='gradual_rotation' else 0);C=(1-w)*R[k]+w*Q[k]
    if scenario=='collapsed_states':C=R.mean(0)
    target.append(C)
   target=np.array(target);y=np.array([np.linalg.cholesky(C)@v for C,v in zip(target,e[600:])]);test=t.ppf(np.clip(ndtr(y),1e-12,1-1e-12),5);out,z,choices=predict(pre,test,check=True)
   for name,M in out.items():
    err=np.linalg.norm(M-target,axis=(1,2))/np.linalg.norm(target,axis=(1,2));ql=c.losses(z,M)
    for segment,sl in [('all',slice(None)),('first100',slice(0,100)),('last100',slice(300,400))]:rows.append(dict(rep=rep,scenario=scenario,method=name,segment=segment,relative_error=err[sl].mean(),qlike=ql[sl].mean()))
   switch.append(dict(rep=rep,scenario=scenario,frozen=pre['frozen'],original=pre['baseline'],ewma_lambda=pre['choice'][0],ewma_shrink=pre['choice'][1],**{k:choices.count(k)/400 for k in ORDER}))
  pd.DataFrame(rows).to_csv(O/'sim.csv',index=False);pd.DataFrame(diag).to_csv(O/'sim_diagnostics.csv',index=False);pd.DataFrame(switch).to_csv(O/'selection.csv',index=False);print('sim',rep+1,flush=True)

def real():
 f=zipfile.ZipFile(P.parent/'data/french49.zip');ls=f.read(f.namelist()[0]).decode().splitlines();a=next(i for i,l in enumerate(ls) if l.startswith(',Agric'));b=a+1
 while b<len(ls) and ls[b][:8].isdigit():b+=1
 df=pd.read_csv(io.StringIO('\n'.join(ls[a:b])),index_col=0);df.index=pd.to_datetime(df.index.astype(str));df=df.loc['2007-01-01':].replace([-99.99,-999],np.nan).dropna()/100
 first=int(np.searchsorted(df.index,pd.Timestamp('2026-01-01')));rows=[];diagnostics=[];choices=[]
 for fold,pos in enumerate(range(first,len(df),63)):
  train=df.iloc[pos-630:pos-126];val=df.iloc[pos-126:pos];test=df.iloc[pos:pos+63];pre=prepare(train.values,val.values,867900+fold);out,z,selected=predict(pre,test.values,True)
  for k,m in pre['mods'].items():diagnostics.append(dict(fold=fold,ewma_lambda=pre['choice'][0],ewma_shrink=pre['choice'][1],frozen_choice=pre['frozen'],model=k,converged=m['fit']['converged'],fallback=m['fallback'],last_train=str(train.index[-1].date()),last_validation=str(val.index[-1].date()),first_test=str(test.index[0].date())))
  for name,M in out.items():
   for date,l in zip(test.index,c.losses(z,M)):rows.append(dict(date=str(date.date()),fold=fold,method=name,qlike=l))
  for date,k in zip(test.index,selected):choices.append(dict(date=str(date.date()),rolling=k,frozen=pre['frozen'],original=pre['baseline']))
  print('real',fold,len(test),str(test.index[-1].date()),flush=True)
 pd.DataFrame(rows).to_csv(O/'real2026.csv',index=False);pd.DataFrame(diagnostics).to_csv(O/'real_diagnostics.csv',index=False);pd.DataFrame(choices).to_csv(O/'real_choices.csv',index=False)
if __name__=='__main__':
 with threadpool_limits(limits=1):sims();real()
