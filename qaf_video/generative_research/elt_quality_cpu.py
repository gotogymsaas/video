"""CPU quality ladder: multihorizon 3D motion and tree feasibility, CMU development only."""
import argparse, json, re, subprocess, time, resource
from pathlib import Path
import numpy as np
from .elt_m01_cpu import REV,SPLITS,valid_clip_path,digest
from .elt_spatial_cpu import fk
from .elt_wisdom import append_wisdom

H=np.array([4,8,15,30])
R=(.0001,.001,.01,.1)
MODES=("local","parent","relational")
def norm(x):return np.linalg.norm(x,axis=-1,keepdims=True)
def features(world,parents,cap):
    q=world-world[:,:1]
    # Four-sample causal smoothing at 30Hz (not antialias at the original 120Hz).
    v=np.diff(q,axis=0,prepend=q[:1])
    t=np.arange(16,len(q)-int(H[-1]))
    if not len(t):return None
    t=t[np.linspace(0,len(t)-1,min(cap,len(t)),dtype=int)]
    j=np.arange(1,len(parents));p=np.asarray(parents)[j]
    base=q[t];bone=base[:,j]-base[:,p]
    v0=v[t[:,None],j]
    parent=v[t[:,None],p]
    avg=np.stack([v[t[:,None]-k,j] for k in range(8)],axis=2).mean(axis=2)
    fast=np.stack([v[t[:,None]-k,j] for k in range(4)],axis=2).mean(axis=2)
    slow=np.stack([v[t[:,None]-k,j] for k in range(4,12)],axis=2).mean(axis=2)
    unit=bone/np.maximum(norm(bone),1e-9)
    rel=v0-parent
    axial=np.sum(rel*unit,axis=-1,keepdims=True)*unit
    tangential=rel-axial
    # Rotation-equivariant vector bases. Shared scalar coefficients per horizon.
    bases=np.stack([v0,fast,avg,fast-slow,parent,bone,axial,tangential,
                    np.cross(unit,rel),np.cross(unit,parent)],axis=-1)
    future=np.stack([q[t+h] for h in H],axis=2)
    y=future[:,j]-base[:,j,None]
    return base,bases,y,future,np.asarray(parents)

def load(manifest,root,cap):
    m=json.loads(manifest.read_text())
    if m["revision"]!=REV or subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV:raise ValueError("wrong CMU revision")
    seen=set();hashes=set()
    for split,ids in SPLITS.items():
        rows=m["splits"][split]
        if len(rows)!=4*len(ids) or any(sum(int(r["subject"])==sid for r in rows)!=4 for sid in ids):raise ValueError("wrong split")
        for r in rows:
            path=r["path"];h=r["sha256"]
            if not valid_clip_path(path,int(r["subject"])) or not re.fullmatch("[0-9a-f]{64}",h) or path in seen or h in hashes:raise ValueError("bad manifest")
            seen.add(path);hashes.add(h)
    data={};short=[]
    for split in ("train","validation"):
        data[split]=[]
        for r in m["splits"][split]:
            p=(root/r["path"]).resolve()
            if not p.is_relative_to(root.resolve()) or digest(p)!=r["sha256"]:raise ValueError("hash mismatch")
            world,names,parents=fk(p.read_text())
            row=features(world,parents,cap)
            if row is None:short.append(r["path"]);continue
            data[split].append((int(r["subject"]),row))
    probe=set(SPLITS["train"][-4:])
    u=[r for r in data["train"] if r[0] not in probe];p=[r for r in data["train"] if r[0] in probe];v=data["validation"]
    for rows,ids in ((u,set(SPLITS["train"])-probe),(p,probe),(v,set(SPLITS["validation"]))):
        if {s for s,_ in rows}!=ids:raise ValueError("short sequences removed an entire ID; cannot compare")
    return u,p,v,short

def gram(rows):
    # X: window,joint,xyz,basis; Y: window,joint,horizon,xyz.
    per={}
    for sid,(_,x,y,_,_) in rows:
        a=x.reshape(-1,x.shape[-1])
        b=y.transpose(0,1,3,2).reshape(-1,len(H))
        per.setdefault(sid,[]).append((a.T@a/len(a),a.T@b/len(a)))
    return tuple(np.mean([np.mean([r[i] for r in clips],axis=0) for clips in per.values()],axis=0) for i in (0,1))

def project(pred,base,parents):
    """Causal tree projection: preserve each currently observed bone length."""
    out=pred.copy()
    for j,p in enumerate(parents):
        if p<0:continue
        b=base[:,j]-base[:,p]
        desired=pred[:,j]-pred[:,p]
        length=norm(b)[:,None,:]
        d=norm(desired)
        fallback=b[:,None,:]/np.maximum(length,1e-12)
        direction=np.where(d>1e-12,desired/np.maximum(d,1e-12),fallback)
        out[:,j]=out[:,p]+length*direction
    return out

def evaluate(rows,weights=None,mode="persist",constrain=False):
    per={}
    for sid,(base,x,y,future,parents) in rows:
        pred=np.repeat(base[:,:,None,:],len(H),axis=2)
        if mode in ("damped","velocity"):
            pred[:,1:]+=x[:,:,:,0][:,:,None,:]*H[None,None,:,None]*(.25 if mode=="damped" else 1.)
        elif weights is not None:
            pred[:,1:]+=np.einsum("njcb,bh->njhc",x[:,:,:,:len(weights)],weights)
        if constrain:pred=project(pred,base,parents)
        j=np.arange(1,len(parents));p=parents[j]
        b=norm(base[:,j]-base[:,p])[:, :, None, 0]
        drift=np.abs(norm(pred[:,j]-pred[:,p])[...,0]-b).mean(axis=(0,1))
        actual=np.abs(norm(future[:,j]-future[:,p])[...,0]-b).mean(axis=(0,1))
        err=norm(pred[:,j]-future[:,j])[...,0].mean(axis=(0,1))
        # Compare secant velocity over irregular future intervals, not physical jerk.
        dt=np.diff(np.r_[0,H])/30
        e=np.concatenate([np.zeros((*pred[:,j].shape[:2],1,3)),pred[:,j]-future[:,j]],axis=2)
        secant=norm(np.diff(e,axis=2)/dt[None,None,:,None])[...,0].mean(axis=(0,1))
        per.setdefault(str(sid),[]).append(np.stack([err,drift,actual,secant]))
    means={k:np.mean(v,axis=0) for k,v in per.items()}
    m=np.mean(list(means.values()),axis=0)
    return {"position":m[0].tolist(),"bone_drift":m[1].tolist(),"reference_bone_drift":m[2].tolist(),"secant_velocity_error":m[3].tolist(),"per_id_position":{k:v[0].tolist() for k,v in means.items()}}

def run(manifest,root,out,cap):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    u,p,v,short=load(manifest,root,cap)
    a,b=gram(u);models={};results={}
    for mode in ("persist","damped","velocity"):
        for proj in (False,True):
            name=mode+("_tree" if proj else "")
            results[name]={"probe":evaluate(p,mode=mode,constrain=proj),"validation":evaluate(v,mode=mode,constrain=proj)}
    # Same features and regularization grid, identical observations.
    for mode,k in zip(MODES,(4,6,10)):
        for lam in R:
            w=np.linalg.solve(a[:k,:k]+lam*np.diag(np.maximum(np.diag(a)[:k],1e-10)),b[:k])
            for proj in (False,True):
                name=mode+"_"+str(lam)+("_tree" if proj else "")
                models[name]=w
                results[name]={"probe":evaluate(p,w,mode,proj),"validation":evaluate(v,w,mode,proj)}
    # Normalize each horizon against probe persistence; selection solely by probe.
    scales=np.maximum(results["persist"]["probe"]["position"],1e-10)
    chosen=min(results,key=lambda k:np.mean(np.asarray(results[k]["probe"]["position"])/scales))
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"quality_weights.npz",**models)
    report={"experiment":"ELT-quality-CPU-v0.1","manifest_sha256":digest(manifest),"horizons_frames":H.tolist(),
       "fps":30,"max_windows_per_clip":cap,"windows":{k:sum(len(r[0]) for _,r in rows) for k,rows in (("update",u),("probe",p),("validation",v))},
       "short_clips_excluded":short,"selected_by_probe":chosen,"results":results,"checkpoint_sha256":digest(out/"quality_weights.npz"),
       "elapsed_seconds":time.perf_counter()-start,"peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
       "test_read":False,"actor_identity_and_rights_verified":False,"phase_controller_used":False,
       "cinematic_model_trained":False,"same_information_classical_equivalent":True,
       "limitations":["FK raw 120Hz decimation","root relative; no root travel or full mesh","tree projection is not collision/contact solver","repeated development validation","no visual quality labels"]}
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_only","report_sha256":digest(out/"report.json")})
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
    for name,r in sorted(results.items(),key=lambda kv:np.mean(np.asarray(kv[1]["probe"]["position"])/scales)):
        print(name,"probe",np.round(r["probe"]["position"],6).tolist(),"validation",np.round(r["validation"]["position"],6).tolist(),"bone_drift",np.round(r["validation"]["bone_drift"],8).tolist())

def smoke():
    t=np.arange(120)/30
    q=np.zeros((120,3,3))
    q[:,1,0]=np.cos(t);q[:,1,1]=np.sin(t);q[:,2]=2*q[:,1]
    p=np.array([-1,0,1])
    r=features(q,p,40);base,x,y,future,parents=r
    assert x.shape==(40,2,3,10) and y.shape==(40,2,4,3)
    rng=np.random.default_rng(22);raw=future+rng.normal(0,.1,future.shape)
    raw[:,0]=0
    z=project(raw,base,p)
    assert np.max(abs(norm(z[:,1:]-z[:,p[1:]])[...,0]-norm(base[:,1:]-base[:,p[1:]])[:,:,None,0]))<1e-9
    rows=[(1,r),(2,r)]
    a,b=gram(rows);w=np.linalg.solve(a+1e-3*np.eye(10),b)
    assert np.isfinite(evaluate(rows,w,"relational",True)["position"]).all()
    print("quality smoke passed; synthetic fixture only")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true")
    p.add_argument("--manifest",type=Path);p.add_argument("--root",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--cap",type=int,default=256)
    a=p.parse_args()
    if a.smoke:smoke()
    else:
        if not all((a.manifest,a.root,a.out)) or not 32<=a.cap<=512:p.error("manifest, root, out and cap 32..512 required")
        run(a.manifest,a.root,a.out,a.cap)
