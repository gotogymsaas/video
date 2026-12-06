"""Real CMU spatial prediction and geometric contact proxy; development-only CPU."""
import argparse, json, re, subprocess, time
from pathlib import Path
import numpy as np
if __package__:
    from .elt_m01_cpu import REV,SPLITS,valid_clip_path,digest
    from .elt_wisdom import append_wisdom
else:
    from elt_m01_cpu import REV,SPLITS,valid_clip_path,digest
    from elt_wisdom import append_wisdom

def rotation(axis,a):
    c,s=np.cos(a),np.sin(a); r=np.broadcast_to(np.eye(3),(len(a),3,3)).copy()
    i,j={"X":(1,2),"Y":(2,0),"Z":(0,1)}[axis]
    r[:,i,i]=c;r[:,j,j]=c;r[:,i,j]=-s;r[:,j,i]=s
    return r

def fk(text):
    head,body=text.split("MOTION",1)
    tokens=iter(re.findall(r"[{}]|[^\s{}]+",head))
    nodes=[];channels=[]
    def expect(word):
        if next(tokens)!=word: raise ValueError("invalid BVH hierarchy")
    def node(name,parent,end=False):
        idx=len(nodes);nodes.append([name,parent,None,[]])
        expect("{");expect("OFFSET")
        nodes[idx][2]=np.array([float(next(tokens)) for _ in range(3)])
        if not end:
            expect("CHANNELS");n=int(next(tokens))
            for _ in range(n):
                ch=next(tokens);nodes[idx][3].append((len(channels),ch));channels.append(ch)
        while True:
            kind=next(tokens)
            if kind=="}":break
            if kind=="JOINT":node(next(tokens),idx)
            elif kind=="End":
                expect("Site");node(name+"_end",idx,True)
            else:raise ValueError("unexpected hierarchy token "+kind)
    expect("HIERARCHY");expect("ROOT");node(next(tokens),-1)
    n=int(re.search(r"Frames:\s*(\d+)",body).group(1))
    dt=float(re.search(r"Frame Time:\s*([\d.eE+-]+)",body).group(1))
    raw=np.fromstring(body.split("Frame Time:",1)[1].split("\n",1)[1],sep=" ").reshape(n,len(channels))
    if not np.isfinite(raw).all() or abs(dt-1/120)>1e-5:raise ValueError("bad motion")
    raw=raw[::4]; n=len(raw)
    scale=sum(np.linalg.norm(v[2]) for v in nodes if v[1]>=0)
    if scale<=0:raise ValueError("bad skeleton scale")
    P=[]; R=[]
    for name,parent,offset,chs in nodes:
        local=np.broadcast_to(offset,(n,3)).copy()
        rot=np.broadcast_to(np.eye(3),(n,3,3)).copy()
        for i,ch in chs:
            if ch[1:]=="rotation":rot=rot@rotation(ch[0],np.deg2rad(raw[:,i]))
            elif ch[1:]=="position":
                local+=rot[:,:,{"X":0,"Y":1,"Z":2}[ch[0]]]*raw[:,i,None]
            else:raise ValueError("unknown channel "+ch)
        if parent<0:P.append(local);R.append(rot)
        else:
            P.append(P[parent]+np.einsum("nij,nj->ni",R[parent],local))
            R.append(R[parent]@rot)
    return np.stack(P,axis=1)/scale,[v[0] for v in nodes],[v[1] for v in nodes]

def features(world,names,parents):
    # Root-relative spatial trajectories; root translation is retained only for contact proxy.
    q=world-world[:,0:1];v=np.diff(q,axis=0,prepend=q[:1])
    calibration=min(30,max(4,len(q)//3))
    t=np.arange(max(4,calibration),len(q)-4)
    if not len(t):raise ValueError("short sequence")
    t=t[np.linspace(0,len(t)-1,min(96,len(t)),dtype=int)]
    j=np.arange(1,len(names));p=np.array(parents)[j]
    h=np.concatenate([v[t[:,None]-k,j] for k in range(4)],axis=2)
    parent=v[t[:,None],p]; bone=q[t[:,None],j]-q[t[:,None],p]
    x=np.concatenate([h,np.ones((*h.shape[:2],1)),parent,bone],axis=2)
    y=q[t[:,None]+4,j]-q[t[:,None],j]
    feet=[i for i,n in enumerate(names) if re.search("foot|toe",n,re.I) and not n.endswith("_end")]
    contact=None
    if feet:
        f=world[:,feet]; speed=np.linalg.norm(np.diff(f,axis=0,prepend=f[:1]),axis=2)
        floor=float(np.quantile(f[:calibration,:,1],.05))
        height=f[:,:,1]-floor
        proxy=(height<.01)&(speed<.003)
        cx=np.stack([height[t],speed[t],speed[t-1],speed[t-2],proxy[t].astype(float),np.ones_like(height[t])],axis=2)
        contact=(cx.reshape(-1,6),proxy[t+4].astype(float).reshape(-1))
    return x.reshape(-1,19),y.reshape(-1,3),contact

def weighted_stats(rows,cols,contact=False):
    subjects=sorted({r[0] for r in rows})
    group=[]
    for sid in subjects:
        parts=[]
        for s,x,y,c in rows:
            if s!=sid or (contact and c is None):continue
            if contact:x,y=c;y=y[:,None]
            x=x[:,:cols];n=len(x)
            parts.append((x.T@x/n,x.T@y/n))
        if parts:group.append(tuple(np.mean([a[i] for a in parts],axis=0) for i in (0,1)))
    if not group:return None
    return tuple(np.mean([a[i] for a in group],axis=0) for i in (0,1))

def fit(rows,cols,contact=False):
    st=weighted_stats(rows,cols,contact)
    if st is None:return None
    a,b=st
    # Relative diagonal regularization to avoid suppressing small coordinate features.
    return np.linalg.solve(a+1e-3*np.diag(np.maximum(np.diag(a),1e-9)),b)

def spatial_eval(rows,models):
    per={}
    for sid,x,y,_ in rows:
        ps={"persist":np.zeros_like(y),"damped":x[:,:3],"velocity":4*x[:,:3],
            "local":x[:,:13]@models["local"],"relational":x@models["relational"]}
        per.setdefault(str(sid),[]).append({k:float(np.linalg.norm(p-y,axis=1).mean()) for k,p in ps.items()})
    return {k:float(np.mean([np.mean([m[k] for m in ms]) for ms in per.values()])) for k in next(iter(per.values()))[0]}

def contact_eval(rows,w):
    per={};labels=[]
    for sid,_,_,c in rows:
        if c is None:continue
        x,y=c;pred=np.clip((x@w).ravel(),0,1)
        labels.extend(y.tolist())
        per.setdefault(str(sid),[]).append([np.mean((x[:,4]-y)**2),np.mean((pred-y)**2)])
    if not per:return None
    b=np.mean([np.mean(v,axis=0) for v in per.values()],axis=0)
    return dict(persistence_brier=float(b[0]),learned_brier=float(b[1]),positive_fraction=float(np.mean(labels)),rows=len(labels),ids=len(per))

def load(manifest,root):
    m=json.loads(manifest.read_text())
    if m["revision"]!=REV or subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV:raise ValueError("wrong revision")
    seen=set();hashes=set()
    for split,ids in SPLITS.items():
        rows=m["splits"][split]
        if len(rows)!=4*len(ids) or any(sum(int(r["subject"])==s for r in rows)!=4 for s in ids):raise ValueError("wrong split")
        for r in rows:
            p=r["path"];h=r["sha256"]
            if not valid_clip_path(p,int(r["subject"])) or not re.fullmatch("[0-9a-f]{64}",h) or p in seen or h in hashes:raise ValueError("bad manifest")
            seen.add(p);hashes.add(h)
    result={}
    for split in ("train","validation"):
        result[split]=[]
        for r in m["splits"][split]:
            p=(root/r["path"]).resolve()
            if not p.is_relative_to(root.resolve()) or digest(p)!=r["sha256"]:raise ValueError("hash mismatch")
            try:x,y,c=features(*fk(p.read_text()))
            except ValueError as exc:raise ValueError(f"{p}: {exc}") from exc
            result[split].append((int(r["subject"]),x,y,c))
    probe=set(SPLITS["train"][-4:])
    return [r for r in result["train"] if r[0] not in probe],[r for r in result["train"] if r[0] in probe],result["validation"]

def smoke():
    header="HIERARCHY ROOT Hip { OFFSET 0 0 0 CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation JOINT Foot { OFFSET 1 0 0 CHANNELS 3 Zrotation Xrotation Yrotation End Site { OFFSET 1 0 0 } } }\nMOTION\nFrames: 160\nFrame Time: 0.008333333\n"
    rows="\n".join("0 0 0 90 0 0 0 0 0" for _ in range(160))
    world,names,parents=fk(header+rows)
    assert np.allclose(world[:,1],[0,.5,0]) and np.allclose(world[:,2],[0,1,0])
    x,y,c=features(world,names,parents)
    assert x.shape[1]==19 and np.allclose(y,0) and c is not None
    rng=np.random.default_rng(1);x=rng.normal(size=(100,19));y=x[:,:3]*.5
    rows=[(1,x,y,None),(2,x,y,None)]
    assert spatial_eval(rows,{"local":fit(rows,13),"relational":fit(rows,19)})["local"]<.01
    print("FK and regression smoke passed; synthetic fixture only")

def run(manifest,root,out):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    u,p,v=load(manifest,root)
    models={"local":fit(u,13),"relational":fit(u,19)}
    probe=spatial_eval(p,models);validation=spatial_eval(v,models)
    selected=min(probe,key=probe.get)
    w=fit(u,6,True);contact=None
    if w is not None:
        models["contact_proxy"]=w
        contact={"probe":contact_eval(p,w),"validation":contact_eval(v,w)}
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"spatial_weights.npz",**models)
    report=dict(experiment="ELT-spatial-CPU-v0.1",manifest_sha256=digest(manifest),test_read=False,
        actor_identity_and_rights_verified=False,selected_by_probe=selected,spatial_probe=probe,
        spatial_validation=validation,unit="Euclidean root-relative error / sum of skeleton offset lengths",
        contact_proxy=contact,contact_definition="Y-up foot/toe joint centers; floor proxy first up to 30 frames; height < .01 and per-frame speed < .003 of skeleton offset sum",
        actual_contact_labels=False,cinematic_model_trained=False,phase_controller_used=False,
        checkpoint_sha256=digest(out/"spatial_weights.npz"),elapsed_seconds=time.perf_counter()-start,
        limitations=["raw 120Hz decimated to 30Hz without anti-alias filter","Euler BVH hierarchy FK; no rig calibration","contact proxy is not actual contact or ground force","exploratory repeated validation","same-information classical equivalent"])
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",dict(status="inconclusive",scope="spatial_and_geometric_proxy",report_sha256=digest(out/"report.json")))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--manifest",type=Path);ap.add_argument("--root",type=Path);ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    if a.smoke:smoke()
    else:
        if not all((a.manifest,a.root,a.out)):ap.error("manifest, root, out required")
        run(a.manifest,a.root,a.out)
