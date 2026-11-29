"""C11–C20: CPU research references, not production perceptual models.

All utilities are supplied proxies. No neural synthesis, biometric inference,
publication approval, or superiority claim. See communication_10 manuscripts.
"""
from __future__ import annotations
import argparse, itertools, json, math
from pathlib import Path
import numpy as np

def _array(x,ndim):
    v=np.asarray(x,float)
    if v.ndim!=ndim or not v.size or not np.isfinite(v).all():
        raise ValueError("invalid finite array")
    return v

def plan_joint(unary,pair,feasible):
    """C11: exact classical chain DP with hard feasibility."""
    U=_array(unary,2);T,M=U.shape;J=np.asarray(pair,float);F=np.asarray(feasible,bool)
    if J.shape!=(T-1,M,M) or not np.isfinite(J).all() or F.shape!=U.shape or T>512 or M>128:
        raise ValueError("invalid chain")
    d=np.where(F[0],U[0],np.inf);parents=[]
    for t in range(1,T):
        matrix=d[:,None]+J[t-1]
        p=np.argmin(matrix,axis=0)
        d=np.where(F[t],U[t]+matrix[p,np.arange(M)],np.inf)
        parents.append(p)
    k=int(np.argmin(d))
    if not np.isfinite(d[k]):return {"status":"abstain","reason":"no feasible sequence"}
    cost=float(d[k]);path=[k]
    for p in reversed(parents):
        k=int(p[k]);path.append(k)
    return {"status":"planned","path":path[::-1],"cost":cost,"solver":"exact_classical_chain_dp"}

def voice_leading(voicings,unary,max_leap=7):
    """C12: symbolic note choices; no audio synthesis."""
    V=_array(voicings,3);U=_array(unary,2)
    T,M,D=V.shape
    if (U.shape!=(T,M) or not 0<=max_leap<=24 or (V<0).any() or (V>127).any()
        or not np.equal(V,np.rint(V)).all()):
        raise ValueError("invalid MIDI voicings")
    F=np.all(np.diff(V,axis=-1)>0,axis=-1)
    delta=np.abs(V[:-1,:,None,:]-V[1:,None,:,:])
    # Penalize each excess leap, including identical simultaneous large leaps.
    J=.05*delta.sum(axis=-1)+.2*(np.maximum(delta-max_leap,0)**2).sum(axis=-1)
    result=plan_joint(U,J,F)
    if result["status"]=="planned":
        result["voicings"]=[V[t,i].astype(int).tolist() for t,i in enumerate(result["path"])]
    return result

def motif_signature(notes,durations):
    """C13: transposition and global tempo invariant symbolic descriptor."""
    n=_array(notes,1);d=_array(durations,1)
    if len(n)<2 or n.shape!=d.shape or (d<=0).any() or (n<0).any() or (n>127).any() or not np.equal(n,np.rint(n)).all():
        raise ValueError("invalid motif")
    return {"intervals":np.diff(n).astype(int).tolist(),"relative_durations":(d/d.sum()).tolist()}

def motif_memory(train,tolerance=.01):
    """C13: centered PCA train-only; serialize basis for later projection."""
    from .bif_engine.components import memory_basis
    mean,basis,report=memory_basis(train,tolerance)
    return {**report,"mean":mean.tolist(),"basis":basis.tolist(),"scope":"training reconstruction only"}

def energy_plan(target,speech,levels=(.25,.5,.75,1.),continuity=.1,mask_weight=.5):
    """C14: choose sectional energy under explicit narrative/voice proxies."""
    t=_array(target,1);s=_array(speech,1);l=_array(levels,1)
    if (s.shape!=t.shape or any((v<0).any() or (v>1).any() for v in (t,s,l))
        or not all(math.isfinite(v) and v>=0 for v in (continuity,mask_weight))):
        raise ValueError("invalid energy policy")
    U=(t[:,None]-l)**2+mask_weight*s[:,None]*l**2
    J=np.broadcast_to(continuity*np.abs(l[:,None]-l[None,:]),(len(t)-1,len(l),len(l)))
    r=plan_joint(U,J,np.ones_like(U,bool))
    r["levels"]=[float(l[i]) for i in r["path"]]
    return r

def smooth_prosody(values,observed,strength=2.):
    """C15: second-difference smoothing on contiguous observed regions only."""
    y=np.asarray(values,float);m=np.asarray(observed,bool)
    if y.ndim!=1 or not len(y) or m.shape!=y.shape or not np.isfinite(y[m]).all() or not math.isfinite(strength) or strength<0:
        raise ValueError("invalid prosody observations")
    out=np.full(y.shape,np.nan)
    ids=np.flatnonzero(m)
    if not len(ids):return out
    for group in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1):
        n=len(group)
        if n<3:out[group]=y[group];continue
        # Dense educational fixture, limit memory; use sparse banded solver later.
        if n>2048:raise ValueError("prosody segment exceeds CPU reference limit")
        D=np.diff(np.eye(n),n=2,axis=0)
        out[group]=np.linalg.solve(np.eye(n)+strength*D.T@D,y[group])
    return out

def voice_candidates(metrics,features,eligible,weights,continuity=.1):
    """C16: rank supplied candidate metrics, never infer consent or identity."""
    A=_array(metrics,3);F=_array(features,3);w=_array(weights,1)
    if (F.shape[:2]!=A.shape[:2] or w.shape!=(A.shape[2],) or (A<0).any()
        or (w<0).any() or w.sum()<=0 or not math.isfinite(continuity) or continuity<0):
        raise ValueError("invalid voice candidates")
    U=A@w/w.sum()
    J=continuity*np.sum((F[:-1,:,None,:]-F[1:,None,:,:])**2,axis=-1)
    return plan_joint(U,J,eligible)

def select_visual(nodes,budget,mandatory=()):
    """C17: exact small dependency-closed subset with hard mandatory nodes."""
    if not 1<=len(nodes)<=18 or not math.isfinite(budget) or budget<0:
        raise ValueError("invalid visual budget")
    ids=[n["id"] for n in nodes];known=set(ids);required=set(mandatory)
    if len(known)!=len(ids) or not required<=known:raise ValueError("invalid visual IDs")
    for n in nodes:
        if (not set(n["requires"])<=known or n["id"] in n["requires"]
            or not math.isfinite(n["cost"]) or n["cost"]<0 or not math.isfinite(n["utility"])):
            raise ValueError("invalid visual node")
    best=None
    for bits in itertools.product((0,1),repeat=len(ids)):
        S={i for i,b in zip(ids,bits) if b}
        if not required<=S:continue
        selected=[n for n in nodes if n["id"] in S]
        if any(not set(n["requires"])<=S for n in selected):continue
        cost=sum(n["cost"] for n in selected)
        if cost>budget+1e-10:continue
        value=sum(n["utility"] for n in selected)
        score=(value,-cost,-len(S))
        if best is None or score>best[0]:best=(score,[i for i in ids if i in S],cost,value)
    if best is None:return {"status":"abstain","reason":"mandatory content does not fit"}
    return {"status":"planned","selected":best[1],"cost":float(best[2]),"utility":float(best[3])}

def simplify_series(t,y,epsilon,mandatory=(),preserve_extrema=True):
    """C18: adaptive sample-space interpolation error bound, no new samples."""
    t=_array(t,1);y=_array(y,1);n=len(t)
    if (n<2 or t.shape!=y.shape or (np.diff(t)<=0).any()
        or not math.isfinite(epsilon) or epsilon<0):
        raise ValueError("invalid ordered series")
    must=set(mandatory)|{0,n-1}
    if any(not isinstance(i,(int,np.integer)) or not 0<=i<n for i in must):
        raise ValueError("invalid mandatory index")
    if preserve_extrema:
        slope=np.diff(y)
        must.update((np.flatnonzero((slope[:-1]*slope[1:]<=0)&(slope[:-1]!=slope[1:]))+1).tolist())
    order=sorted(must);stack=list(zip(order[:-1],order[1:]));keep=set(must)
    while stack:
        i,j=stack.pop()
        if j<=i+1:continue
        yy=y[i]+(y[j]-y[i])*(t[i+1:j]-t[i])/(t[j]-t[i])
        e=np.abs(y[i+1:j]-yy);k=int(np.argmax(e))+i+1
        if e[k-i-1]>epsilon:
            keep.add(k);stack.extend(((i,k),(k,j)))
    ix=sorted(keep);err=float(np.max(np.abs(y-np.interp(t,t[ix],y[ix]))))
    if err>epsilon+1e-10*max(1.,float(np.max(np.abs(y)))):raise ArithmeticError("interpolation check failed")
    return {"indices":ix,"max_sample_error":err,"original_count":n,"retained_count":len(ix),
            "scope":"numerical error at supplied samples only"}

def _luminance(hexcolor):
    if not isinstance(hexcolor,str) or len(hexcolor)!=7 or not hexcolor.startswith("#"):
        raise ValueError("expected #RRGGBB")
    a=np.array([int(hexcolor[i:i+2],16) for i in (1,3,5)])/255
    a=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
    return float(a@np.array([.2126,.7152,.0722]))

def typography_choice(text,measure,width,height,duration,preferred,min_size,foreground,background,max_cps=20.,contrast_min=4.5,leading=1.25,max_lines=3):
    """C19: approximate layout screen; final measured boxes still required."""
    from .presentation_adaptive import fit_lines
    if (not isinstance(text,str) or not text.strip() or not all(math.isfinite(v) and v>0 for v in
            (width,height,duration,max_cps,contrast_min,leading)) or not 1<=min_size<=preferred):
        raise ValueError("invalid typography policy")
    L=sorted([_luminance(foreground),_luminance(background)])
    contrast=(L[1]+.05)/(L[0]+.05);cps=len(text)/duration
    if contrast<contrast_min or cps>max_cps:
        return {"status":"review","reason":"contrast or exposure proxy","contrast":contrast,"cps":cps}
    for size in range(preferred,min_size-1,-1):
        max_fit=min(max_lines,int(height/(size*leading)))
        if max_fit<1:continue
        found=fit_lines(text,measure,width,max_fit,size,size)
        if found is not None:
            return {"status":"planned","font_size":size,"lines":found[1],"contrast":contrast,"cps":cps,
                    "scope":"flat color and approximate height; verify rendered boxes"}
    return {"status":"review","reason":"cannot fit at minimum size","contrast":contrast,"cps":cps}

def review_gate(lower,upper,feasible,gates,verified_bounds=False):
    """C20: decision within supplied model, never grants release."""
    from .bif_engine.components import decide_intervals
    required=("rights","fidelity","accessibility")
    if not all(gates.get(k) is True for k in required):
        return {"status":"abstain","reason":"documentary gates incomplete","production_approved":False}
    d=decide_intervals(lower,upper,feasible,bounds_verified=verified_bounds)
    return {**d,"production_approved":False,"human_review_required":True}

def demo_research(seed=22):
    """Run all ten numerical references; synthetic, independent fixtures."""
    rng=np.random.default_rng(seed)
    U=np.array([[.1,.4],[.3,.1]]);J=np.zeros((1,2,2))
    a=plan_joint(U,J,[[True,True]]*2)
    b=voice_leading([[[48,60,64],[48,64,67]],[[50,62,65],[53,65,69]]],[[0,.2],[.1,0]])
    mem=motif_memory(rng.normal(size=(32,2))@rng.normal(size=(2,6)))
    sig=motif_signature([60,64,67],[.5,.5,1.])
    energy=energy_plan([.3,.8,.5],[.9,.1,.8])
    f0=np.array([120.,124.,121.,np.nan,130.,145.,133.]);p=smooth_prosody(f0,np.isfinite(f0))
    voice=voice_candidates([[[.1,.2],[.2,.1]],[[.3,.2],[.1,.1]]],
                           [[[.4],[.6]],[[.5],[.6]]],[[True,True]]*2,[1,1])
    nodes=[dict(id="source",utility=0,cost=1,requires=[]),
           dict(id="data",utility=4,cost=2,requires=["source"]),
           dict(id="decor",utility=.1,cost=2,requires=[])]
    visual=select_visual(nodes,3,["source","data"])
    t=np.linspace(0,10,201);graph=simplify_series(t,np.sin(t),.03,[100])
    typ=typography_choice("Comprende tu movimiento",lambda s,n:len(s)*n*.55,320,100,3,36,24,"#FFFFFF","#101012")
    gate=review_gate([.8,.4],[.9,.6],[True,True],dict(rights=True,fidelity=True,accessibility=True),True)
    return {"schema":"qaf_communication_research_v1","status":"synthetic_references_executed","seed":seed,
            "stages":{"C11":a,"C12":b,"C13":{"signature":sig,"memory":mem},"C14":energy,
                      "C15":{"guide":[float(x) if np.isfinite(x) else None for x in p]},
                      "C16":voice,"C17":visual,"C18":graph,"C19":typ,"C20":gate},
            "production_approved":False,"perceptual_advantage_demonstrated":False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--seed",type=int,default=22)
    a=p.parse_args(argv)
    if a.out.exists():p.error("refuse to overwrite report")
    from .core import atomic_json
    report=demo_research(a.seed);atomic_json(a.out,report)
    print(json.dumps({"status":report["status"],"stages":len(report["stages"])}))
    return 0

if __name__=="__main__":raise SystemExit(main())
