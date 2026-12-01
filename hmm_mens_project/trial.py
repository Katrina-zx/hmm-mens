import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import ndtr,ndtri,logsumexp
from scipy.linalg import solve_triangular
from scipy.stats import t
from threadpoolctl import threadpool_limits
import run_hmm_experiment as h
from run_experiment import true_correlations,normal_scores,all_estimators,correlation
P=Path(__file__).parent
CASES=['shared','permuted','equal_permuted']
def transform(train,x):
 out=np.empty_like(x);n=len(train)
 for j in range(x.shape[1]):
  s=np.sort(train[:,j]);u=(np.searchsorted(s,x[:,j],'left')+np.searchsorted(s,x[:,j],'right'))/2
  out[:,j]=ndtri(np.clip((u+.5)/(n+1),.5/(n+1),1-.5/(n+1)))
 return out

def filtering(z,m):
 loge=[]
 for C in m['covariance']:
  L=np.linalg.cholesky(C);w=solve_triangular(L,z.T,lower=True)
  loge.append(-.5*(z.shape[1]*np.log(2*np.pi)+2*np.log(np.diag(L)).sum()+(w*w).sum(0)))
 loge=np.array(loge).T;prior=m['initial'].copy();pri=[];post=[]
 for e in loge:
  pri.append(prior.copy());v=np.log(prior)+e;p=np.exp(v-logsumexp(v));post.append(p);prior=p@m['transition']
 return np.array(pri),np.array(post)

def diag_update(z,g,tau):
 return np.array([np.diag(((g[:,s,None]*z*z).sum(0)+tau)/(g[:,s].sum()+tau)) for s in (0,1)])
def main():
 protocol=dict(cases=CASES,train=[240,400],test=400,replications=40,dimension=50,stay=.9,seed=2026120100,models=['PCA10','PCdiag50'],tau=10,starts=3,max_iter=200,tolerance=1e-6,selection='training penalized likelihood within model only',fallback='if either training group n<=50, both group estimates use corresponding pooled estimate',target='true current-state latent correlation; prior and posterior reported separately',fixed_before_run=True)
 (P/'protocol.json').write_text(json.dumps(protocol,indent=2));checks=h.verify_hmm();metrics=[];errors=[]
 with threadpool_limits(limits=1):
  for ci,case in enumerate(CASES):
   for n in [240,400]:
    for rep in range(40):
     seed=2026120100+ci*100000+n*100+rep;rng=np.random.default_rng(seed);R=true_correlations(50,'block')
     if case=='equal_permuted':R[0]=R[1].copy()
     if case!='shared':p=rng.permutation(50);R[1]=R[1][p][:,p]
     truth=np.empty(n+400,int);truth[0]=rng.integers(2)
     for i in range(1,len(truth)):truth[i]=truth[i-1] if rng.random()<.9 else 1-truth[i-1]
     L=np.linalg.cholesky(R);y=np.array([L[k]@rng.normal(size=50) for k in truth]);x=t.ppf(np.clip(ndtr(y),1e-12,1-1e-12),5)
     z=normal_scores(x[:n]);zt=transform(x[:n],x[n:]);ev,v=np.linalg.eigh(z.T@z/n);pooled=all_estimators(z)[0];target=R[truth[n:]];den=np.linalg.norm(target,axis=(1,2))
     for est,C in pooled.items():
      err=np.mean(np.linalg.norm(correlation(C)[None]-target,axis=(1,2))/den)
      for timing in ['prior','posterior']:errors.append(dict(case=case,n=n,rep=rep,model='Pooled',timing=timing,estimator=est,error=err,fallback=False))
     for model,q in [('PCA10',10),('PCdiag50',50)]:
      B=v[:,-q:]/np.sqrt(np.maximum(ev[-q:],1e-10));a=z@B;b=zt@B;old=h.update_covariance
      try:
       if model=='PCdiag50':h.update_covariance=diag_update
       fit=h.fit_hmm(a,max_iter=200,seed=seed+500000)
      finally:h.update_covariance=old
      both=np.vstack([a,b]);pri,post=filtering(both,fit);lab=fit['posterior'].argmax(1);swap=np.mean(lab==truth[:n])<.5;small=min(np.bincount(lab,minlength=2));fallback=small<=50
      # Perturb future RAW data; training transforms and model stay frozen.
      changed=x[n:].copy();changed[200:]+=7;changedz=transform(x[:n],changed)@B
      _,changedp=filtering(np.vstack([a,changedz]),fit)
      np.testing.assert_allclose(changedp[:n+200],post[:n+200],atol=1e-12)
      np.testing.assert_allclose(post[n-1],fit['posterior'][-1],atol=1e-10)
      groups=[pooled,pooled] if fallback else [all_estimators(normal_scores(x[:n][lab==k]))[0] for k in [0,1]]
      for timing,prob in [('prior',pri[n:]),('posterior',post[n:])]:
       aligned=prob[:,::-1] if swap else prob;pred=aligned.argmax(1);yt=truth[n:]
       metrics.append(dict(case=case,n=n,rep=rep,model=model,timing=timing,accuracy=np.mean(pred==yt),balanced_accuracy=np.mean([np.mean(pred[yt==k]==k) for k in [0,1]]),brier=np.mean((aligned[:,1]-yt)**2),converged=fit['converged'],iterations=fit['iterations'],min_group=small,fallback=fallback))
       for est in pooled:
        C=np.array([correlation(g[est]) for g in groups]);mix=np.einsum('tk,kij->tij',prob,C);err=np.mean(np.linalg.norm(mix-target,axis=(1,2))/den)
        errors.append(dict(case=case,n=n,rep=rep,model=model,timing=timing,estimator=est,error=err,fallback=fallback))
     if (rep+1)%10==0:
      pd.DataFrame(metrics).to_csv(P/'metrics.csv',index=False);pd.DataFrame(errors).to_csv(P/'errors.csv',index=False);print(case,n,rep+1,flush=True)
 m=pd.DataFrame(metrics);e=pd.DataFrame(errors)
 m.groupby(['case','n','model','timing']).mean(numeric_only=True).to_csv(P/'metrics_summary.csv')
 e.groupby(['case','n','model','timing','estimator']).error.agg(['mean','std','count']).to_csv(P/'errors_summary.csv')
 (P/'checks.json').write_text(json.dumps(dict(hmm=checks,raw_future_perturbation_checks=480,endpoint_filter_vs_smoother_checks=480,all_passed=True),indent=2))
 print('DONE',flush=True)
if __name__=='__main__':main()
