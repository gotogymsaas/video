"""M12 v0.2: guide-preserving residual learning, CPU, development only."""
import argparse,json,time,resource
from pathlib import Path
import numpy as np
from .elt_neural_raster_cpu import frames,features,measure,diagnostic,QUALITY_SHA
from .elt_quality_cpu import load,H
from .elt_m01_cpu import digest
from .elt_wisdom import append_wisdom

SEEDS=(22,23,24)
SCALES=(0.,.25,.5,1.)
KINDS=("velocity","quality")
def sample(rows,w,size):
    rng=np.random.default_rng(902)
    xs={k:[] for k in KINDS};anchors={k:[] for k in KINDS};ys=[];ws=[]
    for _,row in rows:
        for a,b,c,y in frames(row,w,size):
            flat=y.ravel();n=len(flat)
            active=np.flatnonzero(np.maximum.reduce([flat,a.ravel(),b.ravel(),c.ravel()])>.03)
            # Mixture of uniform and foreground sampling. Inverse-probability
            # weights target full pixel MSE, not foreground-oversampled MSE.
            ids=rng.integers(n,size=256)
            if len(active):
                ids=np.r_[ids,rng.choice(active,128,replace=True)]
                prob=np.full(n,(2/3)/n)
                prob[active]+=(1/3)/len(active)
                imp=1/(n*prob[ids])
            else:imp=np.ones(len(ids))
            ys.append(flat[ids]);ws.append(imp.astype(np.float32))
            for k,g in (("velocity",b),("quality",c)):
                xs[k].append(features(a,g)[ids]);anchors[k].append(g.ravel()[ids])
    return ({k:np.concatenate(v) for k,v in xs.items()},
            {k:np.concatenate(v) for k,v in anchors.items()},
            np.concatenate(ys),np.concatenate(ws))

def fit(x,anchor,y,imp,steps,seed):
    rng=np.random.default_rng(seed);d=x.shape[1];width=24
    W=rng.normal(0,.15,(d,width)).astype(np.float32);b=np.zeros(width,np.float32)
    V=np.zeros(width,np.float32);c=np.array(0.,np.float32)
    ps=[W,b,V,c];m=[np.zeros_like(p) for p in ps];v=[np.zeros_like(p) for p in ps]
    log=[]
    for k in range(1,steps+1):
        ix=rng.integers(len(y),size=512);xx=x[ix];target=y[ix]-anchor[ix]
        W,b,V,c=ps;z=np.tanh(xx@W+b);delta=z@V+c
        e=delta-target;g=2*e*imp[ix]/len(ix);dz=g[:,None]*V[None,:]*(1-z*z)
        grads=[xx.T@dz,dz.sum(axis=0),z.T@g,np.array(g.sum(),np.float32)]
        for j,grad in enumerate(grads):
            m[j]=.9*m[j]+.1*grad;v[j]=.999*v[j]+.001*grad*grad
            ps[j]-=.002*(m[j]/(1-.9**k))/(np.sqrt(v[j]/(1-.999**k))+1e-8)
        if k in (1,steps):log.append(float(np.mean(imp[ix]*e*e)))
    return ps,log

def linear(x,anchor,y,imp):
    a=np.column_stack([x,np.ones(len(x),np.float32)]).astype(np.float64)
    s=np.sqrt(imp.astype(np.float64))
    a*=s[:,None];target=(y-anchor)*s
    return np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@target).astype(np.float32)

def residual(x,p):
    if isinstance(p,np.ndarray):return x@p[:-1]+p[-1]
    W,b,V,c=p;return np.tanh(x@W+b)@V+c

def predictions(a,b,c,models,allowed=None):
    yield "persist",a
    yield "velocity_direct",b
    yield "quality_direct",c
    for k,g in (("velocity",b),("quality",c)):
        f=features(a,g)
        for name,p in models.items():
            if not name.startswith(k+"_"):continue
            options=[s for s in SCALES[1:] if allowed is None or name+"_"+str(s) in allowed]
            if not options:continue
            delta=residual(f,p).reshape(a.shape)
            for scale in options:yield name+"_"+str(scale),np.clip(g+scale*delta,0,1)

def evaluate(rows,w,size,models,allowed=None):
    per={}
    for sid,row in rows:
        sums={};n=0
        for a,b,c,y in frames(row,w,size):
            n+=1
            for name,p in predictions(a,b,c,models,allowed):
                sums[name]=sums.get(name,0)+measure(p,y)
        per.setdefault(sid,[]).append({k:v/n for k,v in sums.items()})
    out={}
    for name in next(iter(per.values()))[0]:
        m=np.mean([np.mean([r[name] for r in v],axis=0) for v in per.values()],axis=0)
        out[name]={"mse_by_horizon":m[:4].tolist(),"soft_iou_by_horizon":m[4:8].tolist(),
                   "temporal_difference_mae":m[8:].tolist(),"mean_soft_iou":float(m[4:8].mean()),
                   "mean_mse":float(m[:4].mean())}
    return out

def select(probe):
    base=probe["quality_direct"]
    eligible=[k for k,v in probe.items() if v["mean_soft_iou"]>=base["mean_soft_iou"]-1e-12
              and v["mean_mse"]<=base["mean_mse"]+1e-12
              and np.all(np.array(v["soft_iou_by_horizon"])>=np.array(base["soft_iou_by_horizon"])-1e-12)]
    return max(eligible,key=lambda k:(probe[k]["mean_soft_iou"],-probe[k]["mean_mse"],k=="quality_direct"))

def run(manifest,root,quality,out,cap,size,steps):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    if digest(quality)!=QUALITY_SHA:raise ValueError("quality checkpoint hash mismatch")
    with np.load(quality,allow_pickle=False) as z:w=z["local_0.01_tree"]
    if w.shape!=(4,4) or not np.isfinite(w).all():raise ValueError("invalid guide")
    u,p,v,short=load(manifest,root,cap)
    x,a,y,imp=sample(u,w,size);models={};logs={}
    for k in KINDS:
        models[k+"_linear"]=linear(x[k],a[k],y,imp)
        for seed in SEEDS:
            name=k+"_mlp"+str(seed)
            models[name],logs[name]=fit(x[k],a[k],y,imp,steps,seed)
    probe=evaluate(p,w,size,models)
    # Select shrink and model on probe only; evaluate each seed's selected
    # scale (or direct reference) to expose seed sensitivity on development.
    selected=select(probe)
    per_seed={}
    for k in KINDS:
        for seed in SEEDS:
            names=[n for n in probe if n.startswith(k+"_mlp"+str(seed)+"_")]
            per_seed[k+str(seed)]=select({n:probe[n] for n in ["quality_direct",*names]})
    validation=evaluate(v,w,size,models,{selected,*per_seed.values()})
    out.mkdir(parents=True,exist_ok=False)
    weights={}
    for k,ps in models.items():
        if isinstance(ps,np.ndarray):weights[k]=ps
        else:weights.update({k+"_"+str(i):a for i,a in enumerate(ps)})
    np.savez_compressed(out/"residual_weights.npz",**weights)
    r={"experiment":"ELT-M12-residual-CPU-v0.2","manifest_sha256":digest(manifest),
       "guide_sha256":QUALITY_SHA,"size":size,"cap":cap,"steps_per_arm":steps,
       "seeds":list(SEEDS),"training_pixels":len(y),"short_clips_excluded":short,
       "loss_first_last":logs,"probe":probe,"selected_by_probe":selected,"per_seed_selected_by_probe":per_seed,
       "validation":validation,"checkpoint_sha256":digest(out/"residual_weights.npz"),
       "elapsed_seconds":time.perf_counter()-start,"peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
       "test_read":False,"actor_identity_and_rights_verified":False,"cinematic_model_trained":False,
       "phase_controller_used":False,"same_information_classical_equivalent":True,
       "limitations":["grayscale skeleton raster, not natural RGB","four discrete horizons","repeated development validation","probe selection over multiple configurations","no perceptual evaluation"]}
    (out/"report.json").write_text(json.dumps(r,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_only","report_sha256":digest(out/"report.json")})
    print(json.dumps({k:v for k,v in r.items() if k not in ("probe","validation")},indent=2))
    for name,m in validation.items():print(name,json.dumps(m))

def smoke():
    a=np.zeros((4,16,16),np.float32);a[:,3:8,4:9]=1
    x=features(a,a);y=a.ravel();imp=np.ones_like(y)
    p,_=fit(x,y,y,imp,20,22)
    assert np.max(abs(residual(x,p)))==0
    assert np.max(abs(residual(x,linear(x,y,y,imp))))==0
    m=measure(a,a);assert np.allclose(m,np.r_[np.zeros(4),np.ones(4),np.zeros(3)])
    print("M12 residual identity smoke passed")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true")
    for k in ("manifest","root","quality","out"):p.add_argument("--"+k,type=Path)
    p.add_argument("--cap",type=int,default=16);p.add_argument("--size",type=int,choices=(32,64),default=64)
    p.add_argument("--steps",type=int,default=800)
    a=p.parse_args()
    if a.smoke:smoke()
    elif all((a.manifest,a.root,a.quality,a.out)) and 8<=a.cap<=32 and 20<=a.steps<=2000:
        run(a.manifest,a.root,a.quality,a.out,a.cap,a.size,a.steps)
    else:p.error("manifest, root, quality, out and bounded cap/steps required")
