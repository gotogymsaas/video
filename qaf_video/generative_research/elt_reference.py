"""QAF-ELT v0.1: bounded exact CPU controller; not a cinema trainer."""
import itertools
import json
import numpy as np


def oriented(a, b, eps=1e-10):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or a.shape[-1] != 2 or not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError('finite paired 2D observations required')
    den = np.linalg.norm(a, axis=-1)*np.linalg.norm(b, axis=-1)
    valid = den > eps
    z = np.sum(a*b, axis=-1)+1j*(a[...,0]*b[...,1]-a[...,1]*b[...,0])
    return np.divide(z, den, out=np.zeros_like(z), where=valid), valid


def fields(mass, distance, intensity, threshold=0.3):
    m, d, f = np.broadcast_arrays(*map(lambda x: np.asarray(x, float), (mass, distance, intensity)))
    if not all(np.isfinite(v).all() and (v >= 0).all() and (v <= 1).all() for v in (m,d,f)) or not 0 < threshold <= 1:
        raise ValueError('normalized fields and positive threshold required')
    g = m/(1+d*d)
    s = np.where(f > 0, f*np.exp(-threshold/np.maximum(f,1e-12)),0.)
    return g, s/(1+s)


def controller(unary, pair, orientation, costs, budget, allowed=None, mixer=.15, tau=1., real_time=.2, readout=(0.,0.), chi=4):
    """Inputs are frozen calibrated costs; orientation is signed on upper edges.
    Enumerates at most 8 binary sites; hard feasibility, no paid resources.
    Nonzero readout coefficients require prior calibration, not test selection.
    """
    u, j, o = map(lambda x: np.asarray(x,float), (unary,pair,orientation))
    c = np.asarray(costs,float); k = len(u)
    a = np.ones(k,bool) if allowed is None else np.asarray(allowed,bool)
    if not (1 <= k <= 8 and u.shape==(k,) and c.shape==(k,) and a.shape==(k,) and j.shape==o.shape==(k,k)):
        raise ValueError('shape or site limit')
    if not all(np.isfinite(v).all() for v in (u,j,o,c)) or (c<0).any() or not np.allclose(j,j.T) or not np.allclose(o,-o.T) or not np.allclose(np.diag(j),0):
        raise ValueError('invalid pair, orientation or costs')
    if not np.isfinite([budget,mixer,tau,real_time,*readout]).all() or min(budget,mixer,tau,real_time)<0 or not 1<=chi<=16:
        raise ValueError('invalid budget or evolution')
    x = np.array(list(itertools.product((0,1),repeat=k)),int)
    feasible = (x@c<=budget+1e-12)&(~x[:,~a].any(axis=1))
    ids = np.flatnonzero(feasible); xf=x[ids]; n=len(ids)
    cost=xf@u+.5*np.einsum('bi,ij,bj->b',xf,j,xf)
    H=np.diag(cost.astype(complex)); lookup={tuple(v):i for i,v in enumerate(xf)}
    for r,v in enumerate(xf):
        for i in range(k):
            w=v.copy(); w[i]^=1; q=lookup.get(tuple(w))
            if q is not None and r<q: H[r,q]=H[q,r]=-mixer
            for l in range(i+1,k):
                if v[i]!=0 or v[l]!=1: continue
                w=v.copy(); w[i],w[l]=1,0; q=lookup.get(tuple(w))
                if q is not None:
                    H[r,q]=-mixer*np.exp(1j*o[i,l]); H[q,r]=H[r,q].conjugate()
    assert np.allclose(H,H.conj().T)
    e,V=np.linalg.eigh(H); psi=np.ones(n,complex)/np.sqrt(n)
    energy0=float(np.vdot(psi,H@psi).real)
    psi=V@(np.exp(-1j*real_time*e)*(V.conj().T@psi))
    psi=V@(np.exp(-tau*(e-e[0]))*(V.conj().T@psi)); psi/=np.linalg.norm(psi)
    energy=float(np.vdot(psi,H@psi).real)
    dense=np.zeros(2**k,complex); dense[ids]=psi
    p=np.abs(dense)**2@x
    coher=np.zeros((k,k)); ent=[]
    for i in range(k):
        rho=rdm(dense,k,[i]); ev=np.linalg.eigvalsh(rho); ev=ev[ev>1e-12]
        ent.append(float(-np.sum(ev*np.log(ev))))
        for l in range(i+1,k): coher[i,l]=2*rdm(dense,k,[i,l])[1,2].imag
    score=cost-readout[0]*(xf@p)-readout[1]*np.einsum('bi,ij,bj->b',xf,coher,xf)
    chosen=int(np.argmin(score)); tensors, fidelity=tt_svd(dense,k,chi)
    # TT approximation is diagnostic only; decisions use exact feasible state.
    return {'action':xf[chosen].tolist(),'expected_occupations':p.tolist(),'energy_before':energy0,'energy_after':energy,
            'norm':float(np.linalg.norm(psi)), 'entropy_nats':ent,'coherence_imag':coher.tolist(),
            'tt_fidelity':fidelity,'tt_elements':sum(t.size for t in tensors),'dense_elements':len(dense),
            'margin':float(np.sort(score)[1]-score[chosen]) if n>1 else None,
            'feasible_states':n,'backend':'exact_dense_reference','tdvp_executed':False,'production_ready':False}


def rdm(psi,k,sites):
    axes=sites+[i for i in range(k) if i not in sites]
    z=psi.reshape([2]*k).transpose(axes).reshape(2**len(sites),-1)
    return z@z.conj().T


def tt_svd(psi,k,chi):
    tensors=[]; r=1; v=psi
    for _ in range(k-1):
        u,s,vh=np.linalg.svd(v.reshape(r*2,-1),full_matrices=False)
        nr=min(chi,len(s)); tensors.append(u[:,:nr].reshape(r,2,nr)); v=s[:nr,None]*vh[:nr]; r=nr
    tensors.append(v.reshape(r,2,1)); z=tensors[0]
    for t in tensors[1:]: z=np.tensordot(z,t,axes=(-1,0))
    z=z.reshape(-1); fidelity=float(abs(np.vdot(psi,z))**2/np.vdot(z,z).real)
    return tensors,min(1.,fidelity)


def self_test():
    z,valid=oriented([1,0],[0,1]); rev,_=oriented([0,1],[1,0]); assert valid and np.isclose(z,1j) and np.isclose(rev,z.conjugate())
    z,valid=oriented([0,0],[1,0]); assert not valid and z==0
    g,s=fields([1,1],[0,1],[0,1]); assert np.allclose(g,[1,.5]) and s[0]==0 and 0<s[1]<1
    j=np.array([[0,-.3,0],[-.3,0,.2],[0,.2,0]]); o=np.array([[0,.7,0],[-.7,0,.4],[0,-.4,0]])
    r=controller([-.4,-.2,-.1],j,o,[1,1,1],2,allowed=[True,True,False]); assert r['action']==[1,1,0]
    assert abs(r['norm']-1)<1e-10 and r['energy_after']<=r['energy_before']+1e-10 and r['tt_fidelity']>1-1e-10
    assert 0<=sum(r['expected_occupations'])<=2+1e-10
    bell=np.array([1,0,0,1],complex)/np.sqrt(2); assert np.allclose(rdm(bell,2,[0]),np.eye(2)/2)
    assert np.isclose(tt_svd(bell,2,1)[1],.5) and np.isclose(tt_svd(bell,2,2)[1],1)
    return {'status':'algebraic_smoke_passed','synthetic_fixture_only':True,'result':r}


if __name__=='__main__':
    print(json.dumps(self_test(),indent=2))
