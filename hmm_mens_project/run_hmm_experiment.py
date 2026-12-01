"""Two-stage experiment: estimate states without using truth, then shrink.

The first stage is a zero-mean, full-covariance Gaussian working HMM on
global normal scores. It is not a correlation-constrained copula HMM.
Fixed covariance penalty, tau/2 * sum(log|C| + tr(C^-1)), gives the exact
M update C_s=(sum gamma_s z z' + tau I)/(sum gamma_s + tau).
Three data-only starts are selected by penalized observed likelihood.
State truth is used ONLY for evaluation and label permutation afterwards.
This is retrospective in-sample smoothing, NOT online forecasting.
"""
import argparse
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.linalg import solve_triangular
from threadpoolctl import threadpool_limits
import matplotlib.pyplot as plt
from run_experiment import normal_scores, all_estimators, simulate, METHODS, verify

EPS = 1e-6

def forward_backward(log_emission, transition, initial):
    total = len(log_emission)
    offsets = log_emission.max(axis=1)
    emission = np.exp(log_emission-offsets[:,None])
    alpha = np.empty((total,2)); scales = np.empty(total)
    alpha[0] = initial*emission[0]
    scales[0] = alpha[0].sum(); alpha[0] /= scales[0]
    for i in range(1,total):
        alpha[i] = (alpha[i-1]@transition)*emission[i]
        scales[i] = alpha[i].sum(); alpha[i] /= scales[i]
    beta = np.ones((total,2))
    transitions = np.zeros((2,2))
    for i in range(total-2,-1,-1):
        future = emission[i+1]*beta[i+1]
        beta[i] = (transition@future)/scales[i+1]
        xi = alpha[i,:,None]*transition*future[None,:]
        transitions += xi/xi.sum()
    posterior = alpha*beta
    posterior /= posterior.sum(axis=1,keepdims=True)
    loglik = float(np.log(scales).sum()+offsets.sum())
    return posterior, transitions, loglik

def expectation(z, covariance, transition, initial, tau):
    log_emission = np.empty((len(z),2))
    penalty = 0.0
    p = z.shape[1]
    for s in (0,1):
        chol = np.linalg.cholesky(covariance[s])
        logdet = 2*np.log(np.diag(chol)).sum()
        standardized = solve_triangular(chol,z.T,lower=True,check_finite=False)
        log_emission[:,s] = -.5*(p*np.log(2*np.pi)+logdet+(standardized**2).sum(axis=0))
        inverse_chol = solve_triangular(chol,np.eye(p),lower=True,check_finite=False)
        penalty += .5*tau*(logdet+(inverse_chol**2).sum())
    posterior, counts, ll = forward_backward(log_emission,transition,initial)
    return posterior,counts,ll-penalty,ll

def update_covariance(z, posterior, tau):
    p = z.shape[1]
    covariance = []
    for s in (0,1):
        weights = posterior[:,s]
        a = (z.T@(weights[:,None]*z)+tau*np.eye(p))/(weights.sum()+tau)
        covariance.append((a+a.T)/2)
    return np.stack(covariance)

def initial_labels(z, start, rng):
    if start == 0:
        _,vectors = np.linalg.eigh(z.T@z/len(z))
        statistic = np.abs(z@vectors[:,-1])
    elif start == 1:
        statistic = (z*z).sum(axis=1)
    else:
        # Random balanced labels, independent of state truth.
        statistic = rng.random(len(z))
    return (statistic>np.median(statistic)).astype(int)

def fit_hmm(z, tau=10.0, starts=3, max_iter=50, seed=0, tolerance=1e-6):
    rng = np.random.default_rng(seed)
    fits = []
    for start in range(starts):
        labels = initial_labels(z,start,rng)
        posterior = np.eye(2)[labels]*.9+.05
        covariance = update_covariance(z,posterior,tau)
        transition = np.array([[.9,.1],[.1,.9]])
        initial = np.array([.5,.5])
        history = []
        for iteration in range(max_iter+1):
            posterior,counts,objective,ll = expectation(z,covariance,transition,initial,tau)
            history.append(objective)
            if len(history)>1:
                difference=history[-1]-history[-2]
                if difference < -1e-6:
                    raise ArithmeticError('Penalized likelihood decreased beyond numerical tolerance.')
                if difference <= tolerance*(1+abs(history[-2])): break
            if iteration==max_iter: break
            covariance=update_covariance(z,posterior,tau)
            transition=counts/counts.sum(axis=1,keepdims=True)
            # Exact row-wise maximization under epsilon bounds for 2 states.
            first=np.clip(transition[:,0],EPS,1-EPS)
            transition=np.column_stack([first,1-first])
            first_initial=np.clip(posterior[0,0],EPS,1-EPS)
            initial=np.array([first_initial,1-first_initial])
        fits.append(dict(posterior=posterior,covariance=covariance,transition=transition,
            initial=initial,objective=objective,loglik=ll,history=history,
            iterations=len(history)-1,converged=iteration<max_iter,start=start))
    best=max(fits,key=lambda result:result['objective'])
    best['start_scores']=[float(f['objective']) for f in fits]
    best['all_monotone']=all(np.min(np.diff(f['history']))>=-1e-6 for f in fits)
    return best

def verify_hmm():
    # Independent exhaustive calculation for every sequence of 5 binary states.
    loge=np.log(np.array([[.4,.7],[.8,.2],[.3,.6],[.9,.4],[.2,.8]]))
    transition=np.array([[.8,.2],[.3,.7]]); initial=np.array([.6,.4])
    weights=[]; paths=[]
    for path in itertools.product((0,1),repeat=5):
        value=initial[path[0]]*np.exp(loge[0,path[0]])
        for i in range(1,5): value*=transition[path[i-1],path[i]]*np.exp(loge[i,path[i]])
        paths.append(path); weights.append(value)
    weights=np.array(weights); total=weights.sum(); weights/=total
    exact=np.zeros((5,2)); exact_counts=np.zeros((2,2))
    for path,weight in zip(paths,weights):
        for i,s in enumerate(path): exact[i,s]+=weight
        for i in range(4): exact_counts[path[i],path[i+1]]+=weight
    gamma,counts,ll=forward_backward(loge,transition,initial)
    np.testing.assert_allclose(gamma,exact,atol=1e-12)
    np.testing.assert_allclose(counts,exact_counts,atol=1e-12)
    np.testing.assert_allclose(ll,np.log(total),atol=1e-12)
    z=normal_scores(np.random.default_rng(99).standard_normal((80,4)))
    fitted=fit_hmm(z,max_iter=20,seed=8)
    assert fitted['all_monotone']
    np.testing.assert_allclose(fitted['posterior'].sum(axis=1),1,atol=1e-12)
    np.testing.assert_allclose(fitted['transition'].sum(axis=1),1,atol=1e-12)
    return {'status':'passed','checks':['forward-backward vs exhaustive 32-path posterior',
        'expected transitions vs exhaustive paths','likelihood vs exhaustive paths',
        'posterior and transition row normalization','fixed penalized objective nondecrease']}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--replications',type=int,default=100)
    parser.add_argument('--seed',type=int,default=20261007)
    parser.add_argument('--tau',type=float,default=10.0)
    parser.add_argument('--starts',type=int,default=3)
    parser.add_argument('--max-iter',type=int,default=50)
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'hmm_results')
    args=parser.parse_args(); output=args.output; output.mkdir(parents=True,exist_ok=True)
    if args.tau<=0 or args.starts<1 or args.replications<2: raise ValueError('Invalid configuration.')
    checks={'mens':verify(),'hmm':verify_hmm()}
    cases=[dict(name='smoke_p10_T2000',p=10,total=2000,stay=.98,structure='equicorrelation'),
        dict(name='block_p50_T400',p=50,total=400,stay=.90,structure='block'),
        dict(name='block_p50_T240',p=50,total=240,stay=.90,structure='block')]
    records=[]; diagnostics=[]; exclusions=[]
    for case_index,case in enumerate(cases):
        print('Running',case['name'],flush=True)
        for replication in range(args.replications):
            seed=args.seed+case_index*100000+replication
            x,y,truth_state,truth_R=simulate(case['p'],case['total'],case['stay'],case['structure'],seed)
            # No ground truth is passed to this fit.
            fit=fit_hmm(normal_scores(x),tau=args.tau,starts=args.starts,
                        max_iter=args.max_iter,seed=seed+500000)
            estimated=fit['posterior'].argmax(axis=1)
            accuracy_direct=np.mean(estimated==truth_state)
            swapped=accuracy_direct<.5
            if swapped: estimated=1-estimated
            accuracy=float(np.mean(estimated==truth_state))
            recalls=[float(np.mean(estimated[truth_state==s]==s)) if np.any(truth_state==s) else None for s in (0,1)]
            diagnostics.append(dict(scenario=case['name'],replication=replication,accuracy=accuracy,
                balanced_accuracy=float(np.mean([r for r in recalls if r is not None])),
                recalls=recalls,iterations=fit['iterations'],converged=fit['converged'],
                all_monotone=fit['all_monotone'],start_scores=fit['start_scores'],
                posterior_confidence=float(fit['posterior'].max(axis=1).mean())))
            example={}
            for s in (0,1):
                masks={'Oracle':truth_state==s,'HMM':estimated==s}
                counts={k:int(v.sum()) for k,v in masks.items()}
                # Common eligibility across BOTH grouping schemes and all methods.
                if min(counts.values())<=case['p']:
                    exclusions.append(dict(scenario=case['name'],replication=replication,state=s+1,
                        counts=counts,reason='At least one grouping has n<=p; excluded for all paired methods.'))
                    continue
                successful={}
                try:
                    for grouping,mask in masks.items():
                        successful[grouping]=all_estimators(normal_scores(x[mask]))[0]
                except ValueError as error:
                    exclusions.append(dict(scenario=case['name'],replication=replication,state=s+1,
                        counts=counts,reason=str(error)))
                    continue
                for grouping,estimators in successful.items():
                    for method,estimate in estimators.items():
                        scales=np.sqrt(np.diag(estimate)); corr=estimate/scales[:,None]/scales[None,:]
                        records.append(dict(scenario=case['name'],replication=replication,state=s+1,
                            grouping=grouping,method=method,n_state=counts[grouping],
                            relative_error=float(np.linalg.norm(estimate-truth_R[s])/np.linalg.norm(truth_R[s])),
                            correlation_error=float(np.linalg.norm(corr-truth_R[s])/np.linalg.norm(truth_R[s]))))
                        if replication==0: example[f'{grouping}_state{s+1}_{method.split()[0]}']=estimate
            if replication==0:
                aligned=fit['posterior'][:,::-1] if swapped else fit['posterior']
                np.savez_compressed(output/(case['name']+'_example.npz'),observed=x,
                    true_state=truth_state+1,estimated_state=estimated+1,posterior=aligned,
                    true_R=truth_R,objective_history=fit['history'],**example)
            if (replication+1)%10==0:
                print(case['name'],replication+1,'/',args.replications,flush=True)
    summary=[]; comparisons=[]
    for case in cases:
        for s in (1,2):
            for grouping in ('Oracle','HMM'):
                for method in METHODS:
                    selected=[r for r in records if r['scenario']==case['name'] and r['state']==s and r['grouping']==grouping and r['method']==method]
                    if selected:
                        values=np.array([r['relative_error'] for r in selected]); norm=np.array([r['correlation_error'] for r in selected])
                        summary.append(dict(scenario=case['name'],state=s,grouping=grouping,method=method,
                            n=len(values),mean=float(values.mean()),sd=float(values.std(ddof=1)),normalized_mean=float(norm.mean())))
                a={r['replication']:r['relative_error'] for r in records if r['scenario']==case['name'] and r['state']==s and r['grouping']==grouping and r['method']=='MENS'}
                b={r['replication']:r['relative_error'] for r in records if r['scenario']==case['name'] and r['state']==s and r['grouping']==grouping and r['method']=='Linear scores'}
                delta=np.array([a[k]-b[k] for k in sorted(a.keys()&b.keys())])
                if len(delta)>1:
                    se=float(delta.std(ddof=1)/np.sqrt(len(delta)))
                    comparisons.append(dict(scenario=case['name'],state=s,grouping=grouping,n=len(delta),
                        mean_MENS_minus_linear=float(delta.mean()),mc_interval_approx_95=[float(delta.mean()-1.96*se),float(delta.mean()+1.96*se)],
                        mens_win_fraction=float(np.mean(delta<0))))
    diagnosis_summary=[]
    for case in cases:
        rows=[d for d in diagnostics if d['scenario']==case['name']]
        diagnosis_summary.append(dict(scenario=case['name'],n=len(rows),
            mean_accuracy=float(np.mean([d['accuracy'] for d in rows])),
            mean_balanced_accuracy=float(np.mean([d['balanced_accuracy'] for d in rows])),
            mean_iterations=float(np.mean([d['iterations'] for d in rows])),
            converged_fraction=float(np.mean([d['converged'] for d in rows])),
            monotone_fraction=float(np.mean([d['all_monotone'] for d in rows]))))
    result=dict(configuration=vars(args)|{'output':str(output)},cases=cases,checks=checks,
        diagnostic_summary=diagnosis_summary,summary=summary,comparisons=comparisons,
        exclusions=exclusions,diagnostics=diagnostics,records=records,
        interpretation='Retrospective same-sequence state grouping and latent correlation estimation; no forecasting claim.')
    (output/'results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
    for ax,case in zip(axes,cases):
        for gi,grouping in enumerate(('Oracle','HMM')):
            means=[]
            for method in METHODS:
                rows=[r for r in records if r['scenario']==case['name'] and r['grouping']==grouping and r['method']==method]
                means.append(np.mean([r['relative_error'] for r in rows]))
            ax.bar(np.arange(3)+(gi-.5)*.35,means,width=.35,label=grouping,
                   color=['#668db3','#d8914e'][gi])
        ax.set_xticks(range(3),['Sample','Linear','MENS']); ax.set_title(case['name'])
        ax.set_ylim(bottom=0); ax.set_ylabel('Relative Frobenius error'); ax.legend()
    fig.suptitle('True groups vs estimated HMM groups: lower error is better')
    fig.savefig(output/'comparison.png',dpi=160); plt.close(fig)
    print(json.dumps({'diagnostics':diagnosis_summary,'summary':summary,
        'comparisons':comparisons,'excluded_groups':len(exclusions)},indent=2),flush=True)

if __name__=='__main__':
    with threadpool_limits(limits=1): main()
