"""Frozen train/validation/test experiment. No truth inputs to fitting/selection."""
from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.linalg import solve_triangular
from scipy.special import ndtr
from scipy.stats import t
from threadpoolctl import threadpool_limits
import trial as old
import run_experiment as r
import run_hmm_experiment as h
P=Path(__file__).parent
METHODS=['PCA10','PCdiag50']

def fit_candidates(train,seed):
 z=r.normal_scores(train);ev,v=np.linalg.eigh(z.T@z/len(z));pooled={k:r.correlation(C) for k,C in r.all_estimators(z)[0].items()};models={}
 for name,q in [('PCA10',10),('PCdiag50',50)]:
  B=v[:,-q:]/np.sqrt(np.maximum(ev[-q:],1e-10));updater=h.update_covariance
  try:
   if name=='PCdiag50':h.update_covariance=old.diag_update
   m=h.fit_hmm(z@B,max_iter=200,seed=seed+500000)
  finally:h.update_covariance=updater
  labels=m['posterior'].argmax(1);count=np.bincount(labels,minlength=2);fallback=count.min()<=50
  if fallback:C=np.array([pooled['MENS'],pooled['MENS']])
  else:C=np.array([r.correlation(r.all_estimators(r.normal_scores(train[labels==k]))[0]['MENS']) for k in (0,1)])
  _,p=old.filtering(z@B,m);models[name]=dict(fit=m,B=B,C=C,trainlabels=labels,prior=p[-1]@m['transition'],fallback=bool(fallback),min_group=int(count.min()))
 return models,pooled

def predict(z,model,initial):
 fit=model['fit'].copy();fit['initial']=initial;prior,post=old.filtering(z@model['B'],fit)
 return prior,post,post[-1]@fit['transition']

def validation_scores(z,prob,C):
 # Common original 50-dimensional score. No projected likelihood comparison.
 mats=np.einsum('tk,kij->tij',prob,C);ql=[];moment=[]
 for y,M in zip(z,mats):
  L=np.linalg.cholesky(M);w=solve_triangular(L,y,lower=True)
  ql.append((2*np.log(np.diag(L)).sum()+w@w)/len(y))
  moment.append((np.sum(M*M)-2*y@M@y)/len(y))
 return float(np.mean(ql)),float(np.mean(moment))

def choose(scores,key):
 # Fixed tie rule; no state truth, test rows, or true matrices enter here.
 return min(METHODS,key=lambda name:(scores[name][key],0 if name=='PCdiag50' else 1))

def main():
 protocol=dict(p=50,training=[240,400],validation=200,test=400,replications=40,seed=2027010100,cases=old.CASES,tau=10,starts=3,max_iter=200,candidates=METHODS,primary_selection='validation mean one-step Gaussian covariance score (logdet M + zT inv(M) z)/50',secondary_selection='validation mean (Frobenius_squared(M)-2 zT M z)/50',downstream='MENS re-ranked within train-only hard groups, normalized to correlation',refit_after_validation=False,selection_ties='PCdiag50',truth_use='evaluation only after choosing',target='latent true-state correlation, not raw-return covariance',scope='fixed regime mechanism over train/validation/test, no concept drift')
 (P/'protocol.json').write_text(json.dumps(protocol,indent=2));records=[];selections=[];diagnostics=[]
 with threadpool_limits(limits=1):
  for ci,case in enumerate(old.CASES):
   for n in [240,400]:
    for rep in range(40):
     seed=2027010100+ci*100000+n*100+rep;rng=np.random.default_rng(seed);R=r.true_correlations(50,'block')
     if case=='equal_permuted':R[0]=R[1].copy()
     if case!='shared':perm=rng.permutation(50);R[1]=R[1][perm][:,perm]
     truth=np.empty(n+600,int);truth[0]=rng.integers(2)
     for i in range(1,len(truth)):truth[i]=truth[i-1] if rng.random()<.9 else 1-truth[i-1]
     L=np.linalg.cholesky(R);y=np.array([L[k]@rng.normal(size=50) for k in truth]);x=t.ppf(np.clip(ndtr(y),1e-12,1-1e-12),5)
     train=x[:n];val=x[n:n+200];test=x[n+200:];models,pooled=fit_candidates(train,seed);zval=old.transform(train,val);scores={};end={}
     for name,m in models.items():
      pri,post,endpoint=predict(zval,m,m['prior']);ql,ms=validation_scores(zval,pri,m['C']);scores[name]=dict(qlike=ql,moment=ms);end[name]=endpoint
      diagnostics.append(dict(case=case,n=n,rep=rep,model=name,converged=m['fit']['converged'],iterations=m['fit']['iterations'],min_group=m['min_group'],fallback=m['fallback']))
     selected={key:choose(scores,key) for key in ['qlike','moment']}
     selections.append(dict(case=case,n=n,rep=rep,selected_qlike=selected['qlike'],selected_moment=selected['moment'],pca_qlike=scores['PCA10']['qlike'],diag_qlike=scores['PCdiag50']['qlike'],pca_moment=scores['PCA10']['moment'],diag_moment=scores['PCdiag50']['moment']))
     # Only now access test data and ground-truth labels for evaluation.
     ztest=old.transform(train,test);target=R[truth[n+200:]];den=np.linalg.norm(target,axis=(1,2));this=[]
     for name,m in models.items():
      prior,post,_=predict(ztest,m,end[name]);swapped=np.mean(m['trainlabels']==truth[:n])<.5
      # Alter future raw observations; earlier filtered probabilities unchanged.
      changed=test.copy();changed[200:]+=9;_,changedpost,_=predict(old.transform(train,changed),m,end[name]);np.testing.assert_allclose(post[:200],changedpost[:200],atol=1e-12)
      for timing,prob in [('prior',prior),('posterior',post)]:
       C=np.einsum('tk,kij->tij',prob,m['C']);delta=C-target;norm=np.linalg.norm(delta,axis=(1,2));aligned=prob[:,::-1] if swapped else prob;accuracy=np.mean(aligned.argmax(1)==truth[n+200:]);brier=np.mean((aligned[:,1]-truth[n+200:])**2)
       this.append(dict(case=case,n=n,rep=rep,method=name,timing=timing,relative_error=float(np.mean(norm/den)),squared_error_per_dim=float(np.mean(norm**2)/50),accuracy=float(accuracy),brier=float(brier)))
     for key,name in selected.items():
      for row in [a for a in this if a['method']==name]:records.append(row|dict(method='Selected_'+key))
     records.extend(this)
     for est in ['MENS','Linear scores']:
      norm=np.linalg.norm(pooled[est][None]-target,axis=(1,2))
      for timing in ['prior','posterior']:records.append(dict(case=case,n=n,rep=rep,method='Pooled_'+est,timing=timing,relative_error=float(np.mean(norm/den)),squared_error_per_dim=float(np.mean(norm**2)/50),accuracy=np.nan,brier=np.nan))
     if (rep+1)%10==0:
      pd.DataFrame(records).to_csv(P/'results.csv',index=False);pd.DataFrame(selections).to_csv(P/'selections.csv',index=False);pd.DataFrame(diagnostics).to_csv(P/'diagnostics.csv',index=False);print(case,n,rep+1,flush=True)
 pd.DataFrame(records).groupby(['case','n','method','timing']).mean(numeric_only=True).to_csv(P/'summary.csv')
 (P/'checks.json').write_text(json.dumps(dict(future_perturbation_checks_passed=480,selection_inputs='validation scores only; test transformation after selection',training_labels='truth used only to map state names for evaluation',complete=True),indent=2));print('DONE',flush=True)
if __name__=='__main__':main()
