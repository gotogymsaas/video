"""Opt-in ELT 2.0 quadratic training step; model-local certificates only."""
import itertools
import numpy as np
try:
    from .elt_wisdom import quadratic_boundary, certificate, append_wisdom
except ImportError:
    from elt_wisdom import quadratic_boundary, certificate, append_wisdom


def step(X, Y, W, updates, metric, costs, budget, allowed, error_bound,
         ledger, metadata):
    """Freeze updates before probe evaluation; never use test here.

    error_bound is an externally justified uniform bound for the frozen
    probe objective, including numerical/model approximation error.
    None means insufficient evidence. Cost units must be consistent.
    This is a single-writer experimental adapter, not a real-world guarantee.
    """
    W=np.asarray(W,float); D=np.asarray(updates,float)
    c=np.asarray(costs,float); a=np.asarray(allowed,bool); k=len(D)
    required=('purpose','question','hypothesis','manifest_sha256','code_version','split','seed','units','rights_review')
    if not all(key in metadata and metadata[key] not in (None,'') for key in required):
        raise ValueError('missing provenance')
    if metadata['split']!='train_probe' or metadata['rights_review']!='approved':
        raise ValueError('only approved development probe permitted')
    if not 1<=k<=8 or c.shape!=(k,) or a.shape!=(k,) or not np.isfinite(c).all() or (c<0).any() or not np.isfinite(budget) or budget<0:
        raise ValueError('invalid resource cap')
    l,j=quadratic_boundary(X,Y,W,D,metric)
    actions=np.array([x for x in itertools.product((0,1),repeat=k) if all(not bit or a[i] for i,bit in enumerate(x))],int)
    actions=actions[actions@c<=budget]; scores=actions@l+np.einsum('bi,ij,bj->b',actions,j,actions)
    if error_bound is None:
        result={'index':None,'margin_lower':None,'status':'insufficient_evidence'}
    else:
        result=certificate(scores,np.full(len(scores),float(error_bound)))
    i=result['index']; chosen=None if i is None else actions[i].tolist()
    changed=i is not None and bool(np.any(actions[i]))
    record=dict(metadata=metadata,decision=result,action=chosen,applied=changed,
                candidate_count=len(actions),budget=float(budget),cost=float(actions[i]@c) if i is not None else 0.,
                scope='frozen_probe_objective_only',real_world_certificate=False,
                probe_change=float(scores[i]) if i is not None else None)
    record['ledger_sha256']=append_wisdom(ledger,record)
    return W+np.einsum('i,ijk->jk',actions[i],D) if changed else W.copy(),record


if __name__=='__main__':
    import tempfile
    from pathlib import Path
    X=np.eye(2); Y=np.eye(2); W=np.zeros((2,2)); D=np.array([[[.5,0],[0,0]],[[0,0],[0,.25]]])
    meta=dict(purpose='synthetic regression',question='Q1',hypothesis='H1',manifest_sha256='synthetic_fixture',code_version='2.0',split='train_probe',seed=0,units='normalized',rights_review='approved')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'audit.jsonl'
        new,r=step(X,Y,W,D,np.eye(2),[1,1],1,[True,True],1e-9,path,meta)
        assert r['applied'] and r['action']==[1,0] and np.allclose(new,D[0])
        for err in (None,1.):
            new,r=step(X,Y,W,D,np.eye(2),[1,1],1,[True,True],err,path,meta)
            assert not r['applied'] and np.array_equal(new,W)
        new,r=step(X,Y,W,D,np.eye(2),[1,1],0,[True,True],1e-9,path,meta)
        assert not r['applied'] and r['action']==[0,0]
        try: step(X,Y,W,D,np.eye(2),[1,1],1,[True,True],1e-9,path,dict(meta,split='test'))
        except ValueError: pass
        else: raise AssertionError('test leakage accepted')
    print('certified_step: 5 scenario checks passed; synthetic only')
