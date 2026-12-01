"""Known-state two-regime benchmark. Independent implementation of MENS v1.

Reference: Karamikabir & Arashi, arXiv:2607.19825v1, Algorithm 1,
equations (5), (6), (11)-(15). This is not an author-code reproduction.
All three methods receive exactly the same normal scores in each true state.
No HMM is fitted. Only the nonsingular p < n branch is implemented.
"""
import argparse
import json
from pathlib import Path
import platform
import numpy as np
import scipy
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata, t as student_t
from scipy.integrate import quad
from sklearn.covariance import ledoit_wolf
import sklearn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

METHODS = ['Sample scores', 'Linear scores', 'MENS']
FLOOR = 1e-8

def normal_scores(x):
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError('Expected finite n-by-p data.')
    return ndtri(rankdata(x, axis=0, method='average') / (len(x) + 1))

def pav(values):
    means, counts = [], []
    for value in values:
        means.append(float(value)); counts.append(1)
        while len(means) >= 2 and means[-2] > means[-1]:
            count = counts[-2] + counts[-1]
            mean = (means[-2]*counts[-2] + means[-1]*counts[-1]) / count
            means[-2:] = [mean]; counts[-2:] = [count]
    return np.repeat(means, counts)

def kernel(x):
    return 3 / (4*np.sqrt(5)) * np.maximum(1-x*x/5, 0)

def hilbert_kernel(x):
    x = np.asarray(x, dtype=float)
    root = np.sqrt(5)
    factor = 1-x*x/5
    term = np.zeros_like(x)
    mask = np.abs(factor) > 1e-14
    # At +/-sqrt(5), the factor times logarithm has limit zero.
    term[mask] = factor[mask] * np.log(np.abs((root-x[mask])/(root+x[mask])))
    return -3*x/(10*np.pi) + 3/(4*root*np.pi) * term

def mens_from_scores(z):
    n, p = z.shape
    if p >= n:
        raise ValueError('This implementation deliberately requires p < n.')
    sample = z.T @ z / n
    lam, vectors = np.linalg.eigh(sample)  # increasing eigenvalue order
    if lam[0] <= 1e-12:
        raise ValueError('Numerically singular sample matrix; no silent fallback.')
    bandwidth = lam * n**(-1/3)
    x = (lam[:, None] - lam[None, :]) / bandwidth[None, :]
    f = np.mean(kernel(x)/bandwidth[None, :], axis=1)
    h = np.mean(hilbert_kernel(x)/bandwidth[None, :], axis=1)
    c = p/n
    denominator = (np.pi*c*lam*f)**2 + (1-c-np.pi*c*lam*h)**2
    raw = lam/denominator
    shrunk = np.maximum(pav(raw), FLOOR)
    estimate = (vectors*shrunk) @ vectors.T
    return (estimate+estimate.T)/2

def correlation(a):
    scale = np.sqrt(np.diag(a))
    return a / scale[:, None] / scale[None, :]

def all_estimators(z):
    sample = z.T @ z / len(z)
    linear, alpha = ledoit_wolf(z, assume_centered=True)
    return dict(zip(METHODS, [sample, linear, mens_from_scores(z)])), float(alpha)

def true_correlations(p, structure):
    if structure == 'equicorrelation':
        matrices = [(1-rho)*np.eye(p)+rho*np.ones((p,p)) for rho in (0.2, 0.6)]
    else:
        # Blocks of size <=5 keep the spectrum bounded as p increases.
        matrices = []
        for rho in (0.2, 0.6):
            a = np.eye(p)
            for start in range(0,p,5):
                end = min(start+5,p)
                a[start:end,start:end] = (1-rho)*np.eye(end-start)+rho
            matrices.append(a)
    return np.stack(matrices)

def simulate(p, total, stay, structure, seed):
    rng = np.random.default_rng(seed)
    truth = true_correlations(p, structure)
    states = np.empty(total, dtype=int)
    states[0] = rng.integers(2)
    for i in range(1,total):
        states[i] = states[i-1] if rng.random() < stay else 1-states[i-1]
    y = np.empty((total,p))
    for s in (0,1):
        selected = states == s
        y[selected] = rng.standard_normal((selected.sum(),p)) @ np.linalg.cholesky(truth[s]).T
    # Coordinate-wise monotone maps preserve the Gaussian copula.
    # Shared t5 margins, not a multivariate t distribution.
    x = student_t.ppf(np.clip(ndtr(y),1e-12,1-1e-12), df=5)
    return x, y, states, truth

def verify():
    rng = np.random.default_rng(123)
    x = rng.standard_normal((150,10))
    z = normal_scores(x)
    np.testing.assert_allclose(z.mean(axis=0),0,atol=1e-14)
    assert np.array_equal(z,normal_scores(np.exp(x)))
    np.testing.assert_allclose(pav([3,1,2,5]),[2,2,2,5])
    # Independent numerical principal-value integrals check formula and sign.
    root = np.sqrt(5)
    for position in (-4.0,-1.0,0.0,1.0,4.0):
        if abs(position) < root:
            integral = quad(lambda u: float(kernel(u)),-root,root,
                            weight='cauchy',wvar=position,epsabs=1e-10)[0]/np.pi
        else:
            integral = quad(lambda u: float(kernel(u))/(u-position),-root,root)[0]/np.pi
        np.testing.assert_allclose(float(hilbert_kernel(position)),integral,atol=2e-10)
    assert np.isfinite(hilbert_kernel(np.array([-root,root]))).all()
    estimates,alpha = all_estimators(z)
    sample = z.T@z/len(z)
    np.testing.assert_allclose(estimates['Linear scores'],
        (1-alpha)*sample+alpha*np.trace(sample)/10*np.eye(10),atol=1e-12)
    for estimate in estimates.values():
        np.testing.assert_allclose(estimate,estimate.T,atol=1e-12)
        assert np.linalg.eigvalsh(estimate).min() > 0
        np.testing.assert_allclose(np.diag(correlation(estimate)),1,atol=1e-12)
    return {'status':'passed','checks':['Hilbert kernel vs independent principal-value quadrature',
        'finite kernel boundary limits','PAV pooled-block solution','rank invariance',
        'zero score means','LW matches identity-target formula','symmetry and positivity',
        'unit diagonal after correlation normalization']}

def summarize(records):
    rows = []
    for scenario in sorted({r['scenario'] for r in records}):
        for s in (1,2):
            for method in METHODS:
                group = [r for r in records if r['scenario']==scenario and r['state']==s and r['method']==method]
                if not group: continue
                row = {'scenario':scenario,'state':s,'method':method,'replications':len(group)}
                for metric in ('relative_error','correlation_error','condition_number','n_state'):
                    values = np.array([r[metric] for r in group])
                    row[metric+'_mean'] = float(values.mean())
                    row[metric+'_sd'] = float(values.std(ddof=1)) if len(values)>1 else 0.0
                rows.append(row)
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--replications',type=int,default=100)
    parser.add_argument('--seed',type=int,default=20261007)
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'results')
    args = parser.parse_args()
    if args.replications < 2: raise ValueError('Use at least two replications.')
    output = args.output; output.mkdir(parents=True,exist_ok=True)
    checks = verify()
    scenarios = [dict(name='smoke_p10_T2000',p=10,total=2000,stay=.98,structure='equicorrelation'),
        dict(name='block_p50_T400',p=50,total=400,stay=.90,structure='block'),
        dict(name='block_p50_T240',p=50,total=240,stay=.90,structure='block')]
    records, skipped = [], []
    invariance_max = 0.0
    for case_index,case in enumerate(scenarios):
        print('Running',case['name'],flush=True)
        for replication in range(args.replications):
            seed = args.seed + case_index*100000 + replication
            x,y,states,truth = simulate(case['p'],case['total'],case['stay'],case['structure'],seed)
            if replication == 0:
                np.savez_compressed(output/(case['name']+'_example.npz'),
                    observed=x,latent=y,true_state=states+1,true_R=truth,seed=seed)
            for s in (0,1):
                n = int((states==s).sum())
                if n <= case['p']:
                    skipped.append(dict(scenario=case['name'],replication=replication,state=s+1,n_state=n,
                        reason='p >= n: outside this implementation scope'))
                    continue
                z = normal_scores(x[states==s])
                invariance_max = max(invariance_max,float(np.max(np.abs(z-normal_scores(y[states==s])))))
                try: estimates,alpha = all_estimators(z)
                except ValueError as error:
                    skipped.append(dict(scenario=case['name'],replication=replication,state=s+1,n_state=n,reason=str(error)))
                    continue
                for method,estimate in estimates.items():
                    eigenvalues = np.linalg.eigvalsh(estimate)
                    records.append(dict(scenario=case['name'],replication=replication,state=s+1,
                        method=method,n_state=n,p=case['p'],relative_error=float(np.linalg.norm(estimate-truth[s])/np.linalg.norm(truth[s])),
                        correlation_error=float(np.linalg.norm(correlation(estimate)-truth[s])/np.linalg.norm(truth[s])),
                        condition_number=float(eigenvalues[-1]/eigenvalues[0]),
                        min_eigenvalue=float(eigenvalues[0]),linear_alpha=alpha if method=='Linear scores' else None))
                if replication==0:
                    np.savez_compressed(output/(case['name']+f'_state{s+1}_estimates.npz'),
                        normal_scores=z,true_R=truth[s],sample=estimates[METHODS[0]],
                        linear=estimates[METHODS[1]],mens=estimates[METHODS[2]])
        print('Finished',case['name'],flush=True)
    summary = summarize(records)
    paired = []
    for case in scenarios:
        for s in (1,2):
            for competitor in METHODS[:2]:
                a={r['replication']:r['relative_error'] for r in records if r['scenario']==case['name'] and r['state']==s and r['method']=='MENS'}
                b={r['replication']:r['relative_error'] for r in records if r['scenario']==case['name'] and r['state']==s and r['method']==competitor}
                delta=np.array([a[k]-b[k] for k in sorted(a.keys()&b.keys())])
                if len(delta):
                    se=float(delta.std(ddof=1)/np.sqrt(len(delta))) if len(delta)>1 else 0
                    paired.append(dict(scenario=case['name'],state=s,competitor=competitor,n=len(delta),
                        mean_MENS_minus_competitor=float(delta.mean()),mc_se=se,
                        mc_interval_approx_95=[float(delta.mean()-1.96*se),float(delta.mean()+1.96*se)],
                        mens_win_fraction=float(np.mean(delta<0))))
    payload=dict(configuration=vars(args)|{'output':str(output)},scenarios=scenarios,checks=checks,
        marginal_invariance_max_score_difference=invariance_max,summary=summary,paired=paired,
        skipped=skipped,records=records,versions={'python':platform.python_version(),
        'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__},
        source='https://arxiv.org/html/2607.19825v1',implementation_status='Independent equation-level implementation; no author-code cross-check')
    (output/'results.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
    for ax,case in zip(axes,scenarios):
        for j,method in enumerate(METHODS):
            row=[r for r in records if r['scenario']==case['name'] and r['method']==method]
            values=np.array([r['relative_error'] for r in row])
            ax.bar(j,values.mean(),color=['#999999','#487cba','#d78334'][j])
            # States within the same trajectory are not independent; compute SE over paired-state trajectory means.
            trajectory_means=[np.mean([r['relative_error'] for r in row if r['replication']==rep])
                              for rep in sorted({r['replication'] for r in row})]
            se=np.std(trajectory_means,ddof=1)/np.sqrt(len(trajectory_means))
            ax.errorbar(j,values.mean(),yerr=1.96*se,color='black',capsize=4)
        ax.set_xticks(range(3),['Sample','Linear','MENS']); ax.set_title(case['name'])
        ax.set_ylabel('Relative Frobenius error'); ax.set_ylim(bottom=0)
    fig.suptitle('Known-state benchmark: lower error is better')
    fig.savefig(output/'comparison.png',dpi=160); plt.close(fig)
    print(json.dumps({'checks':checks,'invariance_difference':invariance_max,'skipped_state_groups':len(skipped),
        'summary':summary,'paired':paired},ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
