"""ELT 2.0 CPU research: exact quadratic boundary, evidence and decision gates."""
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np


def certificate(scores, errors):
    """Minimization over ALL feasible candidates; supplied uniform/per-action bounds."""
    s, e = np.asarray(scores, float), np.asarray(errors, float)
    if s.ndim != 1 or not len(s) or e.shape != s.shape or not np.isfinite(s).all() or not np.isfinite(e).all() or (e < 0).any():
        raise ValueError('invalid bounds')
    i = int(np.argmin(s)); other = np.arange(len(s)) != i
    gap = float(np.min((s-e)[other])-(s+e)[i]) if other.any() else None
    return dict(index=i if gap is None or gap > 0 else None, margin_lower=gap,
                status='certified_given_bounds' if gap is None or gap > 0 else 'abstain')


def next_question(prior, likelihood, utility, cost):
    """One-step expected decision value, discrete calibrated model; not Bellman optimum."""
    p, l, u = map(lambda v: np.asarray(v, float), (prior, likelihood, utility))
    if p.ndim != 1 or l.ndim != 2 or u.ndim != 2 or l.shape[0] != len(p) or u.shape[1] != len(p) or not all(np.isfinite(v).all() for v in (p,l,u)) or (p<0).any() or (l<0).any() or not np.isclose(p.sum(),1) or not np.allclose(l.sum(1),1) or not np.isfinite(cost) or cost<0:
        raise ValueError('invalid probability model')
    before = np.max(u@p)
    after = sum(np.max(u@(p*l[:,j])) for j in range(l.shape[1]))
    return float(after-before-cost)


def quadratic_boundary(X, Y, W, updates, metric):
    """Exact change in mean weighted squared residual for additive parameter updates."""
    X,Y,W,D,M = map(lambda v: np.asarray(v,float), (X,Y,W,updates,metric))
    if X.ndim!=2 or W.ndim!=2 or Y.shape!=(len(X),W.shape[1]) or D.ndim!=3 or D.shape[1:]!=W.shape or X.shape[1]!=W.shape[0] or M.shape!=(W.shape[1],W.shape[1]) or not len(X) or not all(np.isfinite(v).all() for v in (X,Y,W,D,M)) or not np.allclose(M,M.T) or np.linalg.eigvalsh(M).min() < -1e-10:
        raise ValueError('invalid quadratic problem')
    R=X@W-Y; n=len(X); Z=np.array([X@d for d in D]); k=len(D)
    linear=np.array([(2*np.sum((R@M)*z)+np.sum((z@M)*z))/n for z in Z])
    pair=np.zeros((k,k))
    for i in range(k):
        for j in range(i+1,k): pair[i,j]=2*np.sum((Z[i]@M)*Z[j])/n
    return linear,pair


def choose(linear,pair,budget,allowed=None):
    """Exact bounded feasible quadratic solver; no estimated real-world guarantee."""
    k=len(linear)
    if not 1<=k<=8 or not 0<=budget<=k: raise ValueError('bounded reference')
    allowed=np.ones(k,bool) if allowed is None else np.asarray(allowed,bool)
    if allowed.shape!=(k,): raise ValueError('invalid mask')
    a=np.array([x for x in itertools.product((0,1),repeat=k) if sum(x)<=budget and all(not b or allowed[i] for i,b in enumerate(x))])
    s=a@linear+np.einsum('bi,ij,bj->b',a,pair,a)
    i=int(np.argmin(s)); c=certificate(s,np.full(len(s),1e-9))
    return a[i],float(s[i]),c


def append_wisdom(path, record):
    """Single-writer local hash chain, not WORM or authorization of claims."""
    path=Path(path); prev='0'*64
    if path.exists():
        for line in path.read_text().splitlines():
            item=json.loads(line); digest=item.pop('sha256')
            if item['previous']!=prev or digest!=hashlib.sha256(json.dumps(item,sort_keys=True,allow_nan=False).encode()).hexdigest(): raise ValueError('ledger integrity failure')
            prev=digest
    item=dict(previous=prev,record=record)
    item['sha256']=hashlib.sha256(json.dumps(item,sort_keys=True,allow_nan=False).encode()).hexdigest()
    with path.open('a',encoding='utf8') as f: f.write(json.dumps(item,sort_keys=True,allow_nan=False)+'\n')
    return item['sha256']


def demo(seed=22,steps=20):
    """Synthetic coupled linear specialists; separate update/probe/test samples."""
    rng=np.random.default_rng(seed); truth=rng.normal(size=(6,3)); M=np.eye(3)+.4*np.ones((3,3))
    def samples(n):
        x=rng.normal(size=(n,6)); return x,x@truth+.1*rng.normal(size=(n,3))
    X,Y=samples(128); P,Q=samples(128); T,V=samples(256)
    def loss(x,y,w):
        r=x@w-y; return float(np.sum((r@M)*r)/len(x))
    weights={m:np.zeros_like(truth) for m in ('fixed','independent','boundary')}; maxerr=0.
    for step in range(steps):
        for mode,W in weights.items():
            grad=2*X.T@(X@W-Y)@M/len(X); D=np.zeros((3,6,3))
            for i in range(3): D[i,:,i]=-.08*grad[:,i]
            l,j=quadratic_boundary(P,Q,W,D,M)
            if mode=='fixed': a=np.array([int(i in (step%3,(step+1)%3)) for i in range(3)])
            elif mode=='independent': a,_,_=choose(l,np.zeros_like(j),2)
            else: a,_,_=choose(l,j,2)
            delta=np.einsum('i,ijk->jk',a,D)
            maxerr=max(maxerr,abs(loss(P,Q,W+delta)-loss(P,Q,W)-float(a@l+a@j@a)))
            weights[mode]=W+delta
    return dict(seed=seed,steps=steps,test_loss={m:loss(T,V,w) for m,w in weights.items()},max_boundary_error=maxerr,synthetic_only=True)


if __name__=='__main__':
    import tempfile
    assert certificate([0,1],[.1,.1])['index']==0
    assert certificate([0,1],[.6,.6])['index'] is None
    assert np.isclose(next_question([.5,.5],[[1,0],[0,1]],[[1,0],[0,1]],.1),.4)
    assert np.isclose(next_question([.5,.5],[[.5,.5],[.5,.5]],[[1,0],[0,1]],.1),-.1)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'wisdom.jsonl'; append_wisdom(p,{'status':'rejected'}); append_wisdom(p,{'status':'supported'})
        p.write_text(p.read_text().replace('rejected','supported',1))
        try: append_wisdom(p,{})
        except ValueError: pass
        else: raise AssertionError('tampering not detected')
    runs=[demo(s) for s in range(20)]; assert max(r['max_boundary_error'] for r in runs)<1e-10
    print(json.dumps(dict(runs=len(runs),mean_test_loss={m:float(np.mean([r['test_loss'][m] for r in runs])) for m in runs[0]['test_loss']},max_boundary_error=max(r['max_boundary_error'] for r in runs),synthetic_only=True),indent=2))
