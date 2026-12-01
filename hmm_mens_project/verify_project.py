"""Independent numerical checks of components and the proved deterministic bounds."""
import json
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits
import run_experiment as r,run_hmm_experiment as h
from complete_experiments import losses
P=Path(__file__).parent
with threadpool_limits(limits=1):
 checks={'MENS':r.verify(),'HMM':h.verify_hmm()};rng=np.random.default_rng(428)
 for rep in range(100):
  A=rng.normal(size=(7,7));S=A@A.T+np.eye(7);B=rng.normal(size=(7,7));M=B@B.T+np.eye(7);z=rng.normal(size=(3,7))
  expected=np.array([(np.linalg.slogdet(M)[1]+y@np.linalg.solve(M,y))/7 for y in z]);np.testing.assert_allclose(losses(z,np.repeat(M[None],3,0)),expected,atol=1e-12)
  eig=np.linalg.eigvalsh(np.linalg.solve(np.linalg.cholesky(M),S)@np.linalg.inv(np.linalg.cholesky(M).T));gap=np.linalg.slogdet(M)[1]-np.linalg.slogdet(S)[1]+np.trace(np.linalg.solve(M,S))-7
  np.testing.assert_allclose(gap,np.sum(eig-np.log(eig)-1),atol=1e-10);assert gap>=-1e-10
  a,b=rng.random(2);R=np.array([S,M]);est=R+rng.normal(size=(2,7,7))*.1;mix=a*est[1]+(1-a)*est[0];target=b*R[1]+(1-b)*R[0];bound=a*np.linalg.norm(est[1]-R[1])+(1-a)*np.linalg.norm(est[0]-R[0])+abs(a-b)*np.linalg.norm(R[1]-R[0]);assert np.linalg.norm(mix-target)<=bound+1e-10
  val=rng.normal(size=5);emp=val+rng.normal(size=5);test=val+rng.normal(size=5);j=np.argmin(emp);assert test[j]<=test.min()+2*np.max(abs(emp-val))+2*np.max(abs(test-val))+1e-12
 checks['new_checks']={'independent_QLIKE_inverse':100,'QLIKE_eigenvalue_identity':100,'mixture_bound':100,'selection_bound':100}
(P/'results/verification.json').write_text(json.dumps(checks,indent=2,default=str));print('verification passed')
