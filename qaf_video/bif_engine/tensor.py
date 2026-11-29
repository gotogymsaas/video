"""C01: bounded open-chain 1TDVP, direct RDM and residual certificate.

Adapted from the supplied QAF-BIF IV reference (engine.py/residual.py).
QAF research: Juan Manuel Goenaga Castro; prior tensor formalism: Antoni Bancells.
Static Hermitian nearest-neighbor H, product |0...0>, dimensionless time.
Numerical bounds are not interval-arithmetic certificates.
"""
import itertools
import numpy as np

I=np.eye(2,dtype=complex)
X=np.array([[0,1],[1,0]],complex)
Y=np.array([[0,-1j],[1j,0]],complex)
Z=np.diag([1.,-1.]).astype(complex)

def product(k,chi):
    dims=[min(chi,2**min(i,k-i)) for i in range(k+1)]
    out=[]
    for l,r in zip(dims,dims[1:]):
        a=np.zeros((l,2,r),complex)
        for i in range(l): a[i,i//r,i%r]=1
        out.append(a)
    return out

def mpo(h,a,b):
    out=[]
    for i in range(len(h)):
        w=np.zeros((4,4,2,2),complex)
        w[0,0]=w[3,3]=I; w[0,3]=h[i]*Z
        if i<len(h)-1: w[0,1]=a[i]*X; w[0,2]=b[i]*X
        w[1,3]=X; w[2,3]=Y
        if i==0:w=w[:1]
        if i==len(h)-1:w=w[:,3:4]
        out.append(w)
    return out

def left(e,a,w):
    return np.einsum('pal,ptq,abts,lsr->qbr',e,a.conj(),w,a,optimize=True)
def right(e,a,w):
    return np.einsum('ptq,abts,lsr,qbr->pal',a.conj(),w,a,e,optimize=True)
def site(l,w,r):
    h=np.einsum('pal,abts,qbr->ptqlsr',l,w,r,optimize=True)
    return h.reshape(int(np.prod(h.shape[:3])),-1)
def bond(l,r):
    h=np.einsum('pwl,qwr->pqlr',l,r,optimize=True)
    return h.reshape(h.shape[0]*h.shape[1],-1)
def evolve(h,v,dt):
    if not np.allclose(h,h.conj().T,atol=1e-9):
        raise ArithmeticError("non-Hermitian effective Hamiltonian")
    e,u=np.linalg.eigh((h+h.conj().T)/2)
    return (u@(np.exp(-1j*dt*e)*(u.conj().T@v.reshape(-1)))).reshape(v.shape)

def overlap(a,b):
    e=np.ones((1,1),complex)
    for x,y in zip(a,b):
        e=np.einsum('ab,asr,bsq->rq',e,x.conj(),y,optimize=True)
    return e.item()

def sweep(state,w,dt):
    a=[v.copy() for v in state]; k=len(a)
    unit=np.ones((1,1,1),complex)
    rs=[None]*(k+1); rs[k]=unit
    for i in range(k-1,-1,-1):rs[i]=right(rs[i+1],a[i],w[i])
    l=unit
    for i in range(k):
        t=evolve(site(l,w[i],rs[i+1]),a[i],dt/2)
        if i<k-1:
            dl,d,dr=t.shape
            q,c=np.linalg.qr(t.reshape(dl*d,dr))
            a[i]=q.reshape(dl,d,-1)
            l=left(l,a[i],w[i])
            c=evolve(bond(l,rs[i+1]),c,-dt/2)
            a[i+1]=np.tensordot(c,a[i+1],axes=(1,0))
        else:a[i]=t
    ls=[unit]
    for i in range(k-1):ls.append(left(ls[-1],a[i],w[i]))
    r=unit
    for i in range(k-1,-1,-1):
        t=evolve(site(ls[i],w[i],r),a[i],dt/2)
        if i:
            dl,d,dr=t.shape
            q,c=np.linalg.qr(t.reshape(dl,d*dr).T)
            a[i]=q.T.reshape(-1,d,dr)
            r=right(r,a[i],w[i])
            c=evolve(bond(ls[i],r),c.T,-dt/2)
            a[i-1]=np.tensordot(a[i-1],c,axes=(2,0))
        else:a[i]=t
    norm=np.sqrt(max(0,overlap(a,a).real))
    if not np.isfinite(norm) or norm<=0:raise ArithmeticError("invalid state norm")
    a[0]/=norm
    return a

def apply(w,a):
    out=[]
    for x,y in zip(w,a):
        t=np.einsum('uvts,lsr->ultvr',x,y,optimize=True)
        out.append(t.reshape(x.shape[0]*y.shape[0],2,x.shape[1]*y.shape[2]))
    return out

def residual(a,b,w,dt):
    ha,hb=apply(w,a),apply(w,b)
    v=[a,b,ha,hb,apply(w,ha),apply(w,hb)]
    g=np.empty((6,6),complex)
    for i in range(6):
        for j in range(i,6):
            g[i,j]=overlap(v[i],v[j]);g[j,i]=g[i,j].conjugate()
    c1=np.array([-2,2,4j*dt/3,2j*dt/3,dt**2/3,0])
    c2=np.array([-2,2,2j*dt/3,4j*dt/3,0,-dt**2/3])
    def n(c):
        sq=np.vdot(c,g@c).real
        guard=1e-12*np.sum(np.abs(c[:,None].conj()*g*c[None,:]))
        return np.sqrt(max(0,sq)+guard)
    return float((n(c1)+n(c2))/4)

def features(a,lo,hi):
    k=len(a); l=[np.ones((1,1),complex)];r=[None]*(k+1);r[k]=l[0]
    for x in a:l.append(np.einsum('ab,asr,bsq->rq',l[-1],x,x.conj(),optimize=True))
    for i in range(k-1,-1,-1):
        x=a[i];r[i]=np.einsum('asr,bsq,rq->ab',x,x.conj(),r[i+1],optimize=True)
    p=[];c=[]
    for i in range(lo,hi):
        rho=np.einsum('ab,asr,btq,rq->st',l[i],a[i],a[i].conj(),r[i+1],optimize=True)
        p.append((rho[1,1]/np.trace(rho)).real)
        if i<hi-1:
            t=np.tensordot(a[i],a[i+1],axes=(2,0))
            rho=np.einsum('ab,astr,buvq,rq->stuv',l[i],t,t.conj(),r[i+2],optimize=True).reshape(4,4)
            c.append(2*(rho[0,3]/np.trace(rho)).imag)
    return np.array(p),np.array(c)

def evolve_tensor(h,a,b,t,chi,steps):
    w=mpo(h,a,b);s=product(len(h),chi);err=0.
    for _ in range(steps):
        nxt=sweep(s,w,t/steps)
        err+=residual(s,nxt,w,t/steps);s=nxt
    return s,err,sum(x.nbytes for x in s+w)

def exact(h,a,b,t):
    k=len(h)
    if k>8:raise ValueError("exact reference capped at 8 sites")
    H=np.zeros((2**k,2**k),complex)
    def term(i,m,span):
        return np.kron(np.kron(np.eye(2**i),m),np.eye(2**(k-i-span)))
    for i,x in enumerate(h):H+=x*term(i,Z,1)
    for i,(x,y) in enumerate(zip(a,b)):H+=term(i,x*np.kron(X,X)+y*np.kron(X,Y),2)
    v=np.zeros(2**k,complex);v[0]=1
    return evolve(H,v,t)

def exact_features(v,k,lo,hi):
    def rdm(ids):
        rest=[i for i in range(k) if i not in ids]
        x=v.reshape([2]*k).transpose(ids+rest).reshape(2**len(ids),-1)
        return x@x.conj().T
    return (np.array([rdm([i])[1,1].real for i in range(lo,hi)]),
            np.array([2*rdm([i,i+1])[0,3].imag for i in range(lo,hi-1)]))

def qubo(p,c,base,w,budget):
    n=len(p);linear=-base-.6*p
    Q=np.diag(linear)
    for i,v in enumerate(w*c):Q[i,i+1]=Q[i+1,i]=-v/2
    penalty=1+2*np.abs(Q).sum()
    Q+=penalty*np.ones((n,n))-2*penalty*budget*np.eye(n)
    offset=float(penalty*budget**2)
    # Exact bounded solver; compare feasible actions only.
    actions=np.array([x for x in itertools.product((0,1),repeat=n) if sum(x)==budget])
    costs=np.einsum('bi,ij,bj->b',actions,Q,actions)+offset
    ix=np.argsort(costs,kind='stable')
    margin=float(costs[ix[1]]-costs[ix[0]]) if len(ix)>1 else None
    return actions[ix[0]].tolist(),margin,Q.tolist(),offset

def decide(h,a,b,lo,hi,base,w,budget=3,t=.8,max_sites=12,backend="auto"):
    h,a,b,base,w=[np.asarray(v,float) for v in (h,a,b,base,w)]
    k=len(h);n=hi-lo
    if (not 2<=n<=8 or not 0<=lo<hi<=k<=4096 or h.shape!=(k,)
        or a.shape!=b.shape or a.shape!=(k-1,) or base.shape!=(n,) or w.shape!=(n-1,)
        or not all(np.isfinite(v).all() for v in (h,a,b,base,w))
        or not 0<budget<n or not 0<t<=2 or not n<=max_sites<=24
        or backend not in ("auto","tensor","exact")):
        raise ValueError("unsupported chain query")
    history=[]
    op_norm=.6*budget+float(np.sort(np.abs(w))[-(budget-1):].sum() if budget>1 else 0.)
    for pad in range(k):
        l=max(0,lo-pad);r=min(k,hi+pad);size=r-l
        if size>max_sites:break
        cut=t*sum(np.hypot(a[j],b[j]) for j in (l-1,r-1) if 0<=j<k-1)
        hh,aa,bb=h[l:r],a[l:r-1],b[l:r-1]
        configs=[("exact",None,None)] if backend!="tensor" and size<=8 else []
        if backend!="exact":configs += [("tensor",chi,steps) for chi in (2,4) for steps in (4,12)]
        for mode,chi,steps in configs:
            if mode=="exact":
                v=exact(hh,aa,bb,t);p,c=exact_features(v,size,lo-l,hi-l)
                err=1e-10;payload=v.nbytes
            else:
                s,err,payload=evolve_tensor(hh,aa,bb,t,chi,steps)
                p,c=features(s,lo-l,hi-l)
            action,margin,Q,offset=qubo(p,c,base,w,budget)
            eps=2*op_norm*(cut+err)
            record=dict(backend=mode,sites=size,chi=chi,steps=steps,cut=float(cut),
                        residual=float(err),epsilon=float(eps),margin=margin,payload_bytes=int(payload))
            history.append(record)
            if margin is None or margin>2*eps+1e-9:
                return dict(status="numerically_certified_within_chain_model",action=action,
                            qubo=Q,offset=offset,p=p.tolist(),coherence=c.tolist(),history=history,
                            rigorous_roundoff=False,real_world_certificate=False)
        if size==k:break
    return dict(status="abstain",action=None,history=history,real_world_certificate=False)
