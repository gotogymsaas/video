"""Cinema M01 v3: opt-in CPU pilot, train/validation only. NumPy required."""
import argparse, hashlib, json, time, resource, re
from pathlib import Path
import numpy as np
if __package__:
    from .elt_reference import controller
    from .elt_wisdom import append_wisdom
else:
    from elt_reference import controller
    from elt_wisdom import append_wisdom

REV="09a07f54f3bbb58797325f009282d0b2048a2871"
SPLITS={"train":[35,36,38,87,81,131,61,102,7,31,139,132,2,113,142,126,75,134,83,12],
        "validation":[22,115,143,8,32,28],"test":[76,105,29,140,19,135,1,3]}
H=4
M=np.eye(H)+.25*np.diff(np.eye(H),axis=0).T@np.diff(np.eye(H),axis=0)
def wrap(x): return (x+180)%360-180
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def valid_clip_path(path,sid):
    """CMU folders have leading zeroes; both numeric IDs must match."""
    match=re.fullmatch(r"data/([0-9]+)/([0-9]+)_[0-9]+\.bvh",path)
    return bool(match and int(match[1])==int(match[2])==sid)

def read_bvh(p):
    text=p.read_text(); head,body=text.split("MOTION",1)
    names=[]; current=None
    for line in head.splitlines():
        parts=line.split()
        if not parts: continue
        if parts[0] in ("ROOT","JOINT"): current=parts[1]
        if parts[0]=="CHANNELS":
            assert len(parts[2:])==int(parts[1])
            names.extend((current,c) for c in parts[2:])
    import re
    n=int(re.search(r"Frames:\s*(\d+)",body).group(1))
    dt=float(re.search(r"Frame Time:\s*([\d.eE+-]+)",body).group(1))
    raw=np.fromstring(body.split("Frame Time:",1)[1].split("\n",1)[1],sep=" ").reshape(n,len(names))
    if not np.isfinite(raw).all() or abs(dt-1/120)>1e-5: raise ValueError("unexpected motion data")
    # Unwrap, causal four-frame mean, then sample at 30 Hz.
    ids=[i for i,(_,c) in enumerate(names) if c.lower().endswith("rotation")]
    if not ids: raise ValueError("no rotations")
    a=np.rad2deg(np.unwrap(np.deg2rad(raw[:,ids]),axis=0))
    a=np.mean(np.stack([a[j:len(a)-3+j] for j in range(4)]),axis=0)[::4]
    names=[names[i] for i in ids]
    return a,names

def examples(a,names,cap=64):
    # Each angular channel has eight causal increments. Adjacent axes only within same joint.
    t=np.arange(8,len(a)-H)
    if not len(t): raise ValueError("short clip")
    t=t[np.linspace(0,len(t)-1,min(cap,len(t)),dtype=int)]
    v=np.diff(a,axis=0)
    hist=np.stack([v[t-1-j] for j in range(8)],axis=-1)/30.
    y=np.stack([wrap(a[t+j]-a[t]) for j in range(1,H+1)],axis=-1)/30.
    rel=[]
    for c,(joint,axis) in enumerate(names):
        others=[j for j,(n,_) in enumerate(names) if n==joint and j!=c]
        d=[]
        for j in others[:2]:
            u=hist[:,c,:2]; w=hist[:,j,:2]; den=np.linalg.norm(u,axis=1)*np.linalg.norm(w,axis=1)
            ok=den>1e-8
            z=np.divide(np.sum(u*w,axis=1),den,out=np.zeros(len(t)),where=ok)
            q=np.divide(u[:,0]*w[:,1]-u[:,1]*w[:,0],den,out=np.zeros(len(t)),where=ok)
            d.extend([z,q,ok.astype(float)])
        d.extend([np.zeros(len(t))]*(6-len(d)))
        rel.append(np.stack(d,axis=-1))
    base=np.concatenate([hist,np.ones((*hist.shape[:2],1))],axis=-1)
    features=np.concatenate([base,np.stack(rel,axis=1)],axis=-1)
    return features.reshape(-1,15),y.reshape(-1,H)

def stats(clips,cols):
    # Equal weight by subject and clip; sufficient statistics for quadratic loss.
    result=[]
    for sid in sorted({c[0] for c in clips}):
        rows=[]
        for s,x,y in clips:
            if s!=sid: continue
            x=x[:,:cols]; n=len(x)
            rows.append([x.T@x/n,x.T@y/n,y.T@y/n])
        result.append([np.mean([r[i] for r in rows],axis=0) for i in range(3)])
    return tuple(np.mean([r[i] for r in result],axis=0) for i in range(3))

def loss(S,W):
    A,B,C=S
    return float(np.trace(M@(W.T@A@W-2*W.T@B+C)))

def train(update,probe,mode,steps,precondition=False,warm=False):
    A,B,_=update; P,Q,_=probe; W=np.zeros_like(B); trace=[]
    lr=.35/(2*max(np.linalg.eigvalsh(A)[-1],1e-8)*np.linalg.eigvalsh(M)[-1])
    # Same initialization and candidate directions for every selector in a cell.
    if warm: W[0]=.25*np.arange(1,H+1)
    if precondition:
        Pcurv=A+.01*np.diag(np.maximum(np.diag(A),1e-8))
        direction_scale=.35/(2*np.linalg.eigvalsh(M)[-1])
    for k in range(steps):
        grad=2*(A@W-B)@M
        D=np.zeros((H,*W.shape))
        direction=-direction_scale*np.linalg.solve(Pcurv,grad) if precondition else -lr*grad
        for i in range(H): D[i,:,i]=direction[:,i]
        l=np.array([2*np.trace(M@d.T@(P@W-Q))+np.trace(M@d.T@P@d) for d in D])
        j=np.zeros((H,H)); phase=np.zeros_like(j)
        for i in range(H):
            for q in range(i+1,H):
                j[i,q]=j[q,i]=2*np.trace(M@D[i].T@P@D[q])
                u,v=grad[:2,i],grad[:2,q]
                if np.linalg.norm(u)*np.linalg.norm(v)>1e-10:
                    phase[i,q]=np.arctan2(u[0]*v[1]-u[1]*v[0],u@v);phase[q,i]=-phase[i,q]
        import itertools
        actions=np.array([x for x in itertools.product((0,1),repeat=H) if sum(x)<=2])
        full=actions@l+.5*np.einsum("bi,ij,bj->b",actions,j,actions)
        if mode=="fixed": a=np.array([int(i in (k%H,(k+1)%H)) for i in range(H)])
        elif mode=="independent": a=actions[np.argmin(actions@l)]
        elif mode=="boundary": a=actions[np.argmin(full)]
        else:
            scale=max(np.max(np.abs(l)),np.max(np.abs(j)),1e-12)
            r=controller(l/scale,j/scale,phase if mode=="phase" else phase*0,[1]*H,2,readout=(.02,.02))
            a=np.array(r["action"])
        delta=np.einsum("i,ijk->jk",a,D)
        predicted=float(a@l+.5*a@j@a)
        err=abs(loss(probe,W+delta)-loss(probe,W)-predicted)
        if err>1e-8: raise ArithmeticError("quadratic identity failure")
        # Exact frozen-probe no-op gate, not a generalization certificate.
        accepted=predicted < -1e-10
        if accepted: W+=delta
        trace.append(dict(step=k,action=a.tolist(),probe_change=predicted,applied=bool(accepted),identity_error=err,probe_oracle_action=actions[np.argmin(full)].tolist(),probe_oracle_gap=float(predicted-full.min())))
    return W,trace

def metrics(clips,W=None,alpha=0.,cols=15,details=False):
    grouped={}
    for s,x,y in clips:
        p=x[:,:cols]@W if W is not None else alpha*x[:,0,None]*np.arange(1,H+1)
        err=np.abs(wrap((p-y)*30))
        grouped.setdefault(s,[]).append(float(err[:,-1].mean()))
    per={str(s):float(np.mean(v)) for s,v in grouped.items()}
    average=float(np.mean(list(per.values())))
    return {"validation_mae_deg":average,"per_subject_mae_deg":per} if details else average

def run(manifest,root,out,steps,factorial=False):
    start=time.perf_counter(); out.mkdir(parents=True,exist_ok=False)
    m=json.loads(manifest.read_text())
    if m["revision"]!=REV: raise ValueError("wrong corpus revision")
    import subprocess
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV: raise ValueError("wrong checkout")
    seen=set(); hashes=set()
    for split,ids in SPLITS.items():
        rows=m["splits"][split]
        if sorted({int(r["subject"]) for r in rows})!=sorted(ids) or len(rows)!=4*len(ids) or any(sum(int(r["subject"])==sid for r in rows)!=4 for sid in ids): raise ValueError("split mismatch")
        for r in rows:
            sid=int(r["subject"]); p=Path(r["path"])
            if not valid_clip_path(r["path"],sid): raise ValueError(f"invalid CMU path: {p} for ID {sid}")
            if not re.fullmatch(r"[0-9a-f]{64}",r["sha256"]): raise ValueError(f"invalid SHA256: {p}")
            if str(p) in seen: raise ValueError(f"duplicate path: {p}")
            if r["sha256"] in hashes: raise ValueError(f"duplicate content: {p}")
            seen.add(str(p));hashes.add(r["sha256"])
    # Never read test clip bytes. Train/probe split by ID, not overlapping windows.
    clips={k:[] for k in ("train","validation")}
    for split in clips:
        for r in m["splits"][split]:
            p=(root/r["path"]).resolve()
            if not p.is_relative_to(root.resolve()) or digest(p)!=r["sha256"]: raise ValueError("hash mismatch")
            x,y=examples(*read_bvh(p)); clips[split].append((int(r["subject"]),x,y))
    probeids=set(SPLITS["train"][-4:]); u=[c for c in clips["train"] if c[0] not in probeids]; p=[c for c in clips["train"] if c[0] in probeids]; val=clips["validation"]
    report={"experiment":"M01-v3-ELT-development","manifest_sha256":digest(manifest),"test_read":False,"actor_identity_and_rights_verified":False,"status":"exploratory_only","train_ids":16,"probe_ids":4,"validation_ids":6,"steps":steps,"methods":{}}
    report["optimizer_factorial"]=factorial
    models={}
    for alpha in (0,.25,.5,.75,1.):
        report["methods"]["velocity_"+str(alpha)]=metrics(val,alpha=alpha,details=True)
    for cols in (9,15):
        U,P=stats(u,cols),stats(p,cols)
        ridge=np.linalg.solve(U[0]+.01*np.eye(cols),U[1])
        name="ridge_"+str(cols);models[name]=ridge
        report["methods"][name]=metrics(val,ridge,cols=cols,details=True)
        cells=[(False,False),(True,False),(False,True),(True,True)] if factorial else [(False,False)]
        for pre,warm in cells:
            for mode in ("fixed","independent","boundary","phase_off","phase"):
                started=time.perf_counter()
                W,trace=train(U,P,mode,steps,precondition=pre,warm=warm)
                elapsed=time.perf_counter()-started
                name=mode+"_"+str(cols)+(f"_p{int(pre)}w{int(warm)}" if factorial else "")
                models[name]=W
                counts=np.sum([r["action"] if r["applied"] else [0]*H for r in trace],axis=0)
                report["methods"][name]={**metrics(val,W,cols=cols,details=True),"updates":sum(r["applied"] for r in trace),"horizon_update_counts":counts.tolist(),"oracle_action_matches":sum(r["action"]==r["probe_oracle_action"] for r in trace),"train_seconds":elapsed,"trace":trace}
        if factorial:
            report.setdefault("conditioning",{})[str(cols)]={"gram_eigenvalues":np.linalg.eigvalsh(U[0]).tolist(),"feature_second_moments":np.diag(U[0]).tolist()}
    np.savez_compressed(out/"development_weights.npz",**models)
    report["checkpoint_sha256"]=digest(out/"development_weights.npz")
    report["elapsed_seconds"]=time.perf_counter()-start
    report["peak_rss_kib_linux"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["cinematic_model_trained"]=False
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_only","report_sha256":digest(out/"report.json"),"manifest_sha256":digest(manifest)})
    return report

def smoke():
    rng=np.random.default_rng(22); a=np.cumsum(rng.normal(size=(100,3)),axis=0)
    x,y=examples(a,[("hip","Xrotation"),("hip","Yrotation"),("hip","Zrotation")])
    assert x.shape[1]==15 and y.shape[1]==4
    u=stats([(1,x[:90],y[:90])],15);p=stats([(2,x[90:],y[90:])],15)
    for mode in ("fixed","independent","boundary","phase_off","phase"):
        w,t=train(u,p,mode,5)
        assert np.isfinite(w).all() and max(r["identity_error"] for r in t)<1e-8
    for pre,warm in ((True,False),(False,True),(True,True)):
        for mode in ("fixed","independent","boundary","phase_off","phase"):
            w,t=train(u,p,mode,5,precondition=pre,warm=warm)
            assert np.isfinite(w).all() and max(r["identity_error"] for r in t)<1e-8
    print("synthetic smoke passed; no CMU data read")

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--manifest",type=Path);ap.add_argument("--root",type=Path);ap.add_argument("--out",type=Path);ap.add_argument("--steps",type=int,default=40);ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--factorial",action="store_true",help="compare preconditioning and warm start on development only")
    a=ap.parse_args()
    if a.smoke: smoke()
    else:
        if not all((a.manifest,a.root,a.out)) or not 1<=a.steps<=100: ap.error("manifest, root, out and 1..100 steps required")
        r=run(a.manifest,a.root,a.out,a.steps,a.factorial)
        print(json.dumps({**r,"methods":{k:{j:v for j,v in m.items() if j!="trace"} for k,m in r["methods"].items()}},indent=2))
