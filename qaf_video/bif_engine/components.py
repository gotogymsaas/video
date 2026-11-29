"""C02–C09: CPU implementations for the Cinema BIF research route.

All numerical objectives operate on supplied arrays, not inferred rights or
unobserved physical quantities. No external model is downloaded or trained.
"""
import math
from collections import deque
import numpy as np

def finite(x,ndim=None):
    a=np.asarray(x,float)
    if (ndim is not None and a.ndim!=ndim) or not a.size or not np.isfinite(a).all():
        raise ValueError("invalid numerical array")
    return a

def observe(P,H,noise,g,costs,budget,penalty=0.):
    """C02: greedy target variance reduction with known Gaussian model."""
    P,H,noise,g,costs=[finite(x) for x in (P,H,noise,g,costs)]
    d=len(g); n=len(H)
    if (P.shape!=(d,d) or H.shape!=(n,d) or noise.shape!=costs.shape or costs.shape!=(n,)
        or not np.allclose(P,P.T) or np.linalg.eigvalsh(P).min() < -1e-10
        or (noise<=0).any() or (costs<=0).any()
        or not math.isfinite(budget) or budget<0 or not math.isfinite(penalty) or penalty<0):
        raise ValueError("invalid observation model")
    P=P.copy(); pending=set(range(n));selected=[];spent=0.;before=float(g@P@g)
    while pending:
        cand=[]
        for i in sorted(pending):
            if spent+costs[i]>budget+1e-12:continue
            v=P@H[i]; den=float(H[i]@v+noise[i])
            gain=float(g@v)**2/den
            cand.append((gain-penalty*costs[i],i,v,den))
        if not cand:break
        score,i,v,den=max(cand,key=lambda x:(x[0],-x[1]))
        if score<=0:break
        P-=np.outer(v,v)/den;P=(P+P.T)/2
        spent+=costs[i];pending.remove(i);selected.append(i)
    return {"selected":selected,"spent":float(spent),"variance_before":before,
            "variance_after":float(g@P@g),"posterior":P}

def motion_metrics(q,fps,edges,lengths,contact,foot):
    """C03: position units must be declared by caller, not inferred from pixels."""
    q=finite(q,3); e=np.asarray(edges,int); lengths=finite(lengths,1)
    if len(q)<4 or not math.isfinite(fps) or fps<=0 or e.shape!=(len(lengths),2):
        raise ValueError("invalid motion window")
    contact=np.asarray(contact,bool)
    if contact.shape!=(len(q),) or not 0<=foot<q.shape[1] or (e<0).any() or (e>=q.shape[1]).any():
        raise ValueError("invalid joint/contact")
    v=np.diff(q,axis=0)*fps; j=np.diff(q,n=3,axis=0)*fps**3
    bones=np.linalg.norm(q[:,e[:,0]]-q[:,e[:,1]],axis=-1)
    m=contact[1:]&contact[:-1]
    return dict(jerk_rms=float(np.sqrt(np.mean(j*j))),
                bone_rmse=float(np.sqrt(np.mean((bones-lengths)**2))),
                stance_speed=float(np.mean(np.linalg.norm(v[m,foot],axis=-1))) if m.any() else None)

def correct_motion(q,mask,edges,lengths,contact,foot,lo,hi,smooth=.15,contact_weight=2.,bone_weight=.5,iterations=30):
    """C03: bounded local regularized optimization; not a biomechanical simulator.
    q is an explicitly supplied initial estimate, mask marks real observations.
    Outside [lo,hi) is fixed; validate physical units and contacts independently.
    """
    q=finite(q,3); t,j,d=q.shape
    m=np.asarray(mask,bool); e=np.asarray(edges,int); lengths=finite(lengths,1);c=np.asarray(contact,bool)
    if (not 4<=t<=512 or not 0<=lo<hi<=t or m.shape!=(t,j) or c.shape!=(t,)
        or not 0<=foot<j or e.shape!=(len(lengths),2) or (e<0).any() or (e>=j).any()
        or (lengths<=0).any() or not 1<=iterations<=100
        or not all(math.isfinite(v) and v>=0 for v in (smooth,contact_weight,bone_weight))):
        raise ValueError("invalid motion correction")
    D=np.diff(np.eye(t),n=3,axis=0)
    C=np.diff(np.eye(t),axis=0)[c[1:]&c[:-1]]
    def fun(x):
        r=(x-q)*m[...,None]; dd=(D@x.reshape(t,-1)); cc=C@x[:,foot]
        loss=np.sum(r*r)+smooth*np.sum(dd*dd)+contact_weight*np.sum(cc*cc)
        grad=2*r+2*smooth*(D.T@dd).reshape(x.shape)
        grad[:,foot]+=2*contact_weight*C.T@cc
        for (a,b),L in zip(e,lengths):
            z=x[:,a]-x[:,b]; n=np.linalg.norm(z,axis=-1)
            loss+=bone_weight*np.sum((n-L)**2)
            v=2*bone_weight*(n-L)[:,None]*z/np.maximum(n[:,None],1e-12)
            grad[:,a]+=v;grad[:,b]-=v
        grad[:lo]=0;grad[hi:]=0
        return float(loss),grad
    x=q.copy();initial,grad=fun(x);loss=initial
    for _ in range(iterations):
        rate=.1
        for trial in range(20):
            y=x-rate*grad;v,g=fun(y)
            if v<=loss-1e-4*rate*np.sum(grad*grad):break
            rate*=.5
        else:break
        x,loss,grad=y,v,g
    return x,{"loss_before":initial,"loss_after":loss,"region":[lo,hi],
              "imputed_count":int((~m[lo:hi]).sum()),"physical_validation":False}

def cloth_step(A,b,interior,boundary):
    """C04: Schur elimination for an SPD linearization only."""
    A=finite(A,2);b=finite(b,1);I=np.asarray(interior,int);B=np.asarray(boundary,int)
    if (A.shape!=(len(b),len(b)) or not np.allclose(A,A.T) or not len(I) or not len(B)
        or sorted(np.r_[I,B].tolist())!=list(range(len(b)))):
        raise ValueError("invalid cloth partition")
    chol=np.linalg.cholesky(A)
    aii=A[np.ix_(I,I)];aib=A[np.ix_(I,B)]
    X=np.linalg.solve(aii,aib); y=np.linalg.solve(aii,b[I])
    S=A[np.ix_(B,B)]-aib.T@X
    x=np.zeros_like(b);x[B]=np.linalg.solve(S,b[B]-aib.T@y);x[I]=y-X@x[B]
    residual=float(np.linalg.norm(A@x-b))
    m=float(np.linalg.eigvalsh(A).min())
    return x,{"residual":residual,"linear_error_bound_numerical":residual/m,
              "boundary_size":len(B),"nonlinear_cloth_validated":False}

def align_anchors(A,B):
    """C05: rigid reference alignment, with explicit degeneracy check."""
    A,B=finite(A,2),finite(B,2)
    if A.shape!=B.shape or A.shape[1] not in (2,3) or len(A)<A.shape[1]:
        raise ValueError("invalid anchors")
    ac,bc=A.mean(0),B.mean(0);a,b=A-ac,B-bc
    if min(np.linalg.matrix_rank(a),np.linalg.matrix_rank(b))<A.shape[1]-1:
        raise ValueError("unidentifiable reference")
    u,_,vt=np.linalg.svd(a.T@b);sign=np.ones(A.shape[1]);sign[-1]=np.linalg.det(u@vt)
    R=(u*sign)@vt;t=bc-ac@R
    return R,t,float(np.sqrt(np.mean((A@R+t-B)**2)))

def memory_basis(train,tol=.01):
    """C05/C07: data-only PCA basis; learn exclusively on training observations."""
    train=finite(train,2)
    if not 0<tol<1 or len(train)<2:raise ValueError("invalid compression")
    mean=train.mean(0);_,s,vt=np.linalg.svd(train-mean,full_matrices=False)
    energy=np.cumsum(s*s)
    if energy[-1]<=0:raise ValueError("constant reference")
    rank=int(np.searchsorted(energy,(1-tol)*energy[-1])+1)
    return mean,vt[:rank].T,{"rank":rank,"discarded_fraction":float(max(0,1-energy[rank-1]/energy[-1]))}

def reduced_update(mean,P,F,Q,H,R,y):
    """C05: Kalman update in a supplied reduced coordinate system."""
    mean,P,F,Q,H,R,y=[finite(x) for x in (mean,P,F,Q,H,R,y)]
    prior=F@mean;cov=F@P@F.T+Q
    K=np.linalg.solve(H@cov@H.T+R,H@cov).T
    x=prior+K@(y-H@prior);J=np.eye(len(mean))-K@H
    out=J@cov@J.T+K@R@K.T
    return x,(out+out.T)/2

def select_control(candidates,budget,max_risk,synthetic=False):
    """C06: rank eligible plans, not proof of rights or real neural conditioning."""
    if not math.isfinite(budget) or budget<0 or not math.isfinite(max_risk) or not 0<=max_risk<=1:
        raise ValueError("invalid control budget")
    feasible=[]
    for c in candidates:
        nums=[c[k] for k in ("cost","risk","predicted_loss","cost_weight")]
        if not all(math.isfinite(v) and v>=0 for v in nums):raise ValueError("invalid control score")
        if (c.get("kind") in ("pose","depth","canny") and c.get("verified_pair") is True
            and c.get("rights_review_record") and c.get("cost")<=budget and c.get("risk")<=max_risk
            and (synthetic or c.get("synthetic") is not True)):
            feasible.append(c)
    if not feasible:return {"status":"abstain","reason":"no eligible verified control"}
    c=min(feasible,key=lambda x:(x["predicted_loss"]+x["cost_weight"]*x["cost"],x["id"]))
    return {"status":"planned_synthetic" if synthetic else "planned_pending_execution",
            "control_id":c["id"],"reference_sha256":c.get("reference_sha256"),
            "expected_loss":c["predicted_loss"],"neural_execution":False}

def allocate_ranks(options,budget,max_states=100000):
    """C07: exact DP for discrete additive proxy; no training or weight changes."""
    dp={0:(0.,[])}
    if not isinstance(budget,int) or budget<0 or not options:raise ValueError("invalid budget")
    for layer in options:
        nxt={}
        for used,(loss,ranks) in dp.items():
            for rank,cost,err in layer:
                if not isinstance(rank,int) or not isinstance(cost,int) or rank<0 or cost<0 or not math.isfinite(err) or err<0:
                    raise ValueError("invalid rank option")
                k=used+cost;v=loss+err
                if k<=budget and (k not in nxt or v<nxt[k][0]):nxt[k]=(v,ranks+[rank])
                if len(nxt)>max_states:raise ValueError("rank DP budget exceeded")
        if not nxt:raise ValueError("rank budget infeasible")
        dp=nxt
    k=min(dp,key=lambda i:(dp[i][0],i))
    return {"params":k,"proxy_loss":dp[k][0],"ranks":dp[k][1],"trained":False}

def plan_chain(unary,pair,budget=None,costs=None):
    """C08: exact chain DP, optional integer global budget."""
    U=finite(unary,2);J=finite(pair,3) if len(U)>1 else np.asarray(pair,float)
    T,M=U.shape
    if J.shape!=(T-1,M,M) or T>512 or M>32:raise ValueError("invalid chain")
    if budget is None:budget=0;costs=np.zeros((T,M),int)
    C=np.asarray(costs)
    if not isinstance(budget,int) or not 0<=budget<=1000 or C.shape!=U.shape or C.dtype.kind not in "iu" or (C<0).any():
        raise ValueError("invalid plan budget")
    dp={(a,int(C[0,a])):(float(U[0,a]),[a]) for a in range(M) if C[0,a]<=budget}
    for t in range(1,T):
        nxt={}
        for (prev,spent),(v,path) in dp.items():
            for a in range(M):
                k=spent+int(C[t,a])
                if k>budget:continue
                value=v+float(U[t,a]+J[t-1,prev,a]);key=(a,k)
                if key not in nxt or value<nxt[key][0]:nxt[key]=(value,path+[a])
        dp=nxt
        if not dp:break
    if not dp:raise ValueError("no feasible chain")
    key=min(dp,key=lambda k:(dp[k][0],k[1],k[0]))
    return {"path":dp[key][1],"cost":dp[key][0],"spent":key[1]}

def allocate_samples(variance,importance,costs,budget):
    """C08: integer greedy marginal variance reduction; equal costs optimal."""
    v,w,c=[finite(x,1) for x in (variance,importance,costs)]
    if (v.shape!=w.shape or v.shape!=c.shape or (v<0).any() or (w<0).any()
        or (c<=0).any() or not math.isfinite(budget) or budget<c.sum()
        or budget/min(c)>100000):raise ValueError("invalid sample budget")
    n=np.ones(len(v),int)
    while True:
        valid=c<=budget-float(n@c)+1e-10
        gain=np.where(valid,v*w/(n*(n+1)*c),-1)
        i=int(np.argmax(gain))
        if gain[i]<=0:break
        n[i]+=1
    return {"samples":n.tolist(),"spent":float(n@c),"proxy_variance":float(np.sum(v*w/n))}

def ancestors(targets,parents,limit):
    """C09: exact closure ONLY if parents is complete."""
    seen=set(targets);todo=deque(seen)
    if len(seen)>limit:return None
    while todo:
        n=todo.popleft()
        if n not in parents:raise ValueError("missing dependency record")
        for p in parents[n]:
            if p not in seen:
                seen.add(p)
                if len(seen)>limit:return None
                todo.append(p)
    return seen

def compose_roi(original,candidate,alpha):
    """C09: composite linear arrays; exact outside alpha>0 before encode."""
    x,y,a=[finite(v) for v in (original,candidate,alpha)]
    if x.shape!=y.shape or a.shape!=x.shape[:-1]+(1,) or (a<0).any() or (a>1).any():
        raise ValueError("invalid region")
    out=x*(1-a)+y*a
    return out,{"outside_max_change":float(np.max(np.abs(out-x)[np.broadcast_to(a==0,x.shape)],initial=0)),
                "changed_fraction":float(np.mean(a>0)),"neural_inpainting":False}

def decide_intervals(lower,upper,feasible,bounds_verified=False):
    """C10: bounds must be justified outside this routine."""
    lo,hi=finite(lower,1),finite(upper,1); f=np.asarray(feasible,bool)
    if lo.shape!=hi.shape or f.shape!=lo.shape or (lo>hi).any():raise ValueError("invalid bounds")
    ids=np.flatnonzero(f)
    if not len(ids):return {"status":"abstain","reason":"infeasible"}
    if not bounds_verified:return {"status":"empirical_review","action":int(ids[np.argmax(lo[ids])])}
    a=int(ids[np.argmax(lo[ids])]);other=ids[ids!=a]
    margin=float(lo[a]-max(hi[other])) if len(other) else None
    if margin is None or margin>0:return {"status":"certified_within_supplied_model","action":a,"margin":margin}
    return {"status":"refine_or_abstain","action":None,"margin":margin}
