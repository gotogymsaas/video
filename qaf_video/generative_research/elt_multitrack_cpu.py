"""CPU multi-track ELT development suite. Real angular data and separate synthetic pilots.
Never opens reserved test clips; no production or Azure jobs."""
import argparse, json, time
from pathlib import Path
import numpy as np
if __package__:
    from .elt_m01_context import load, predict, evaluate, experiment, global_policy
    from .elt_m01_cpu import H, wrap, digest, stats
    from .elt_wisdom import append_wisdom
else:
    from elt_m01_context import load, predict, evaluate, experiment, global_policy
    from elt_m01_cpu import H, wrap, digest, stats
    from elt_wisdom import append_wisdom

NAMES=("fixed_025","reversal","ridge9","ridge15","velocity_1")
OBJECTIVES=("angle_h4","velocity","acceleration","jerk")

def candidates(x,weights,policy):
    h=np.arange(1,H+1)
    return np.stack([.25*x[:,0,None]*h,
        predict(x,policy)[:,None]*x[:,0,None]*h,
        x[:,:9]@weights["ridge9"],x@weights["ridge15"],
        x[:,0,None]*h],axis=1)

def errors(x,y,p):
    # Degrees; derivatives per 30Hz frame. Wrap errors before differencing.
    e=wrap((p-y[:,None,:])*30)
    e=np.concatenate([np.zeros((*e.shape[:2],3)),e],axis=2)
    return np.stack([np.abs(e[:,:,-1]),
        np.abs(np.diff(e,axis=2)[:,:,-4:]).mean(axis=2),
        np.abs(np.diff(e,n=2,axis=2)[:,:,-4:]).mean(axis=2),
        np.abs(np.diff(e,n=3,axis=2)[:,:,-4:]).mean(axis=2)],axis=2)

def context(x,kind):
    rev=(np.sum(x[:,:7]*x[:,1:8]<0,axis=1)>=2).astype(int)
    if kind=="reversal": return rev
    if kind=="relational":
        first=x[:,11]>.5; second=x[:,14]>.5
        valid=first|second
        wedge=np.where(first,x[:,10],x[:,13])
        return 3*rev+np.where(valid,(wedge>=0).astype(int),2)
    return np.zeros(len(x),int)

def tables(clips,weights,policy,kind):
    ids=sorted({c[0] for c in clips}); n={"global":1,"reversal":2,"relational":6}[kind]
    by={}; coverage={}
    for sid in ids:
        rows=[(x,y) for s,x,y in clips if s==sid]
        t=np.zeros((n,len(NAMES),len(OBJECTIVES))); mass=np.zeros(n)
        for x,y in rows:
            e=errors(x,y,candidates(x,weights,policy)); b=context(x,kind)
            for j in range(n):
                mask=b==j
                t[j]+=e[mask].sum(axis=0)/(len(rows)*len(x))
                mass[j]+=mask.sum()/(len(rows)*len(x))
        by[str(sid)]=t;coverage[str(sid)]=mass
    return by,coverage

def choose(t,c,scales,objective=None):
    total=np.mean(list(t.values()),axis=0)
    masses=np.array(list(c.values()))
    score=total[:,:,objective]/scales[objective] if objective is not None else (total/scales).mean(axis=2)
    global_choice=int(np.argmin(score.sum(axis=0)))
    # Do not fit narrow contexts with negligible support or fewer than two IDs.
    return [int(np.argmin(row)) if masses[:,j].mean()>=.02 and (masses[:,j]>0).sum()>=2 else global_choice for j,row in enumerate(score)]

def measure(t,actions):
    per={sid:np.sum([a[j,choice] for j,choice in enumerate(actions)],axis=0) for sid,a in t.items()}
    return dict(zip(OBJECTIVES,np.mean(list(per.values()),axis=0).tolist()))

def motion(u,p,v,out):
    policies,_,_,_=experiment(u,p,v)
    policy=policies["reversal"]
    weights={}
    for n in (9,15):
        a,b,_=stats(u,n)
        weights["ridge"+str(n)]=np.linalg.solve(a+.01*np.eye(n),b)
    np.savez_compressed(out/"motion_weights.npz",**weights)
    (out/"motion_reversal.json").write_text(json.dumps(policy,indent=2))
    p0,c0=tables(p,weights,policy,"global")
    v0,_=tables(v,weights,policy,"global")
    scales=np.maximum(np.array(list(measure(p0,[0]).values())),1e-8)
    report={"scope":"real CMU angular trajectories; no ground contact, sport labels, or video appearance",
            "reference_metrics":{name:measure(v0,[i]) for i,name in enumerate(NAMES)},"policies":{}}
    for kind in ("global","reversal","relational"):
        tp,cp=tables(p,weights,policy,kind); tv,_=tables(v,weights,policy,kind)
        for objective in [None,0,1,2,3]:
            a=choose(tp,cp,scales,objective)
            name=kind+"_"+("joint" if objective is None else OBJECTIVES[objective])
            report["policies"][name]={"experts":[NAMES[i] for i in a],"probe":measure(tp,a),"validation":measure(tv,a)}
    # Same-info classical exact table is the matched control, not a quantum claim.
    report["same_information_classical_equivalent"]=True
    report["selected_joint_by_probe"]=min((k for k in report["policies"] if k.endswith("_joint")),
        key=lambda k:np.mean(np.array(list(report["policies"][k]["probe"].values()))/scales))
    return report

def synth_data(track,n,seed):
    rng=np.random.default_rng(seed)
    x=rng.uniform(-1,1,(n,4));a,b,c,d=x.T
    # Each target is a specified toy simulator, not a real domain corpus.
    if track=="04_textile": y=a+.1*b; z=b+.1*(-(1.5+.5*c)*a-(.4+.2*d)*b)
    elif track=="06_camera": y=.7*a+.3*b+.15*c*d; z=.6*b+.25*c+.15*a*d
    elif track=="07_prosody": y=.8+.2*a+.12*b*c; z=.5+.12*d-.15*a*b
    elif track=="08_music": y=.5+.3*a+.15*b*c; z=.6+.2*b+.12*a*d
    elif track=="09_graphics": y=a+.2*b+.1*b*c; z=b+.2*c+.1*a*d
    elif track=="10_typography": y=1.2+.25*a+.2*b+.15*a*b; z=.6+.2*c+.1*c*d
    elif track=="11_narrative": y=.5+.15*a+.15*b+.2*a*c; z=.5+.2*d-.15*b*c
    else: raise ValueError(track)
    return x,np.column_stack([y,z])+rng.normal(0,.01,(n,2))

def design(x,rel):
    a,b,c,d=x.T
    z=np.column_stack([np.ones(len(x)),x])
    return np.column_stack([z,a*b,a*c,a*d,b*c,b*d,c*d]) if rel else z

def synthetic(out):
    results={};models={}
    for i,track in enumerate(("04_textile","06_camera","07_prosody","08_music","09_graphics","10_typography","11_narrative")):
        x,y=synth_data(track,1024,100+i); p,q=synth_data(track,256,200+i);v,w=synth_data(track,512,300+i)
        cells={}
        for rel in (False,True):
            X=design(x,rel); name="relations" if rel else "individual"
            W=np.linalg.solve(X.T@X+.01*np.eye(X.shape[1]),X.T@y);models[track+"_"+name]=W
            cells[name]={"probe_mae":float(np.abs(design(p,rel)@W-q).mean()),"synthetic_evaluation_mae":float(np.abs(design(v,rel)@W-w).mean())}
        results[track]={"status":"synthetic_only","metrics":cells,"same_information_classical_equivalent":True}
    np.savez_compressed(out/"synthetic_weights.npz",**models)
    return results

def smoke():
    rng=np.random.default_rng(22)
    x=rng.normal(size=(40,15))*.1;x[:,11]=1;x[:,14]=0
    y=x[:,0,None]*np.arange(1,H+1)*.25
    pol=global_policy(.25)
    w={"ridge9":np.zeros((9,H)),"ridge15":np.zeros((15,H))}
    t,c=tables([(1,x,y),(2,x,y)],w,pol,"reversal")
    assert measure(t,[0,0])["angle_h4"]<1e-10
    assert max(measure(t,[0,0]).values())<1e-10
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        assert len(synthetic(Path(d)))==7
    print("suite smoke passed; no real corpus read")

def run(manifest,root,out):
    start=time.perf_counter()
    if out.exists(): raise FileExistsError(out)
    u,p,v=load(manifest,root)
    out.mkdir(parents=True,exist_ok=False)
    real=motion(u,p,v,out)
    synth=synthetic(out)
    r={"experiment":"ELT-multitrack-CPU-v0.1","manifest_sha256":digest(manifest),
       "test_read":False,"actor_identity_and_rights_verified":False,
       "motion_tracks":{"01_motion":"real angular prediction","02_biomechanics":"real angular derivative proxy, not sport-specific","05_continuity":"real angular jerk proxy, not visual continuity"},
       "real_motion":real,"synthetic_tracks":synth,
       "blocked":{"03_contact":"requires FK, floor calibration and actual contact labels","12_neural_video":"requires rights-reviewed grouped MP4 corpus and neural environment"},
       "real_domain_data_still_required_for_synthetic_tracks":True,
       "phase_controller_used":False,"cinematic_model_trained":False,
       "artifacts":{f.name:digest(f) for f in out.iterdir() if f.is_file()},
       "elapsed_seconds":time.perf_counter()-start}
    (out/"report.json").write_text(json.dumps(r,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_and_separate_synthetic_pilots","report_sha256":digest(out/"report.json")})
    print(json.dumps(r,indent=2))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--smoke",action="store_true");ap.add_argument("--manifest",type=Path)
    ap.add_argument("--root",type=Path);ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    if a.smoke: smoke()
    else:
        if not all((a.manifest,a.root,a.out)): ap.error("manifest, root and out required")
        run(a.manifest,a.root,a.out)
