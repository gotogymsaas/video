"""M01 v3.2: context-dependent damped predictor; development only, NumPy CPU."""
import argparse, json, time, subprocess
from pathlib import Path
import numpy as np
if __package__:
    from .elt_m01_cpu import REV,SPLITS,valid_clip_path,read_bvh,examples,digest,wrap,H
    from .elt_wisdom import append_wisdom
else:
    from elt_m01_cpu import REV,SPLITS,valid_clip_path,read_bvh,examples,digest,wrap,H
    from elt_wisdom import append_wisdom

GRID=np.array([0,.0625,.125,.1875,.25,.375,.5,.625,.75,1.])
SHRINK=(0.,.25,.5,.75,1.)
KINDS=("activity","reversal","dot","unsigned_wedge","signed_wedge")
def observable(x,kind):
    if kind=="activity":
        return np.mean(np.abs(x[:,:8]),axis=1),np.ones(len(x),bool)
    if kind=="reversal":
        return np.mean(x[:,:7]*x[:,1:8]<0,axis=1),np.ones(len(x),bool)
    # First valid same-joint relation; do not interpret invalid phase as zero.
    first=x[:,11]>.5; second=x[:,14]>.5
    dot=np.where(first,x[:,9],x[:,12])
    wedge=np.where(first,x[:,10],x[:,13])
    value={"dot":dot,"unsigned_wedge":np.abs(wedge),"signed_wedge":wedge}[kind]
    return value,first|second

def weights(clips):
    ids={s for s,_,_ in clips}
    counts={s:sum(c[0]==s for c in clips) for s in ids}
    return [1/(len(ids)*counts[s]*len(x)) for s,x,_ in clips]

def bins(x,kind,cuts):
    v,ok=observable(x,kind)
    return np.where(ok,np.searchsorted(cuts,v,side="right"),-1)

def scores(clips,kind=None,cuts=None):
    # Exact finite-action MAE loss table, additive across disjoint contexts.
    n=1 if kind is None else len(cuts)+1
    table=np.zeros((n,len(GRID))); mass=np.zeros(n)
    for (s,x,y),w in zip(clips,weights(clips)):
        b=np.zeros(len(x),int) if kind is None else bins(x,kind,cuts)
        err=np.abs(wrap((x[:,0,None]*H*GRID[None,:]-y[:,-1,None])*30))
        for i in range(n):
            mask=b==i
            table[i]+=w*err[mask].sum(axis=0)
            mass[i]+=w*mask.sum()
    return table,mass

def fit(clips,kind,global_alpha):
    values=[]
    for _,x,_ in clips:
        v,ok=observable(x,kind); values.append(v[ok])
    v=np.concatenate(values)
    cuts=np.unique(np.quantile(v,[1/3,2/3])).tolist() if len(v) else []
    table,mass=scores(clips,kind,cuts)
    a=[float(GRID[np.argmin(row)]) if m>0 else global_alpha for row,m in zip(table,mass)]
    return dict(kind=kind,cuts=cuts,bin_alpha=a,bin_mass=mass.tolist(),global_alpha=global_alpha,shrink=1.)

def predict(x,policy):
    g=policy["global_alpha"]
    if policy["kind"] is None: return np.full(len(x),g)
    b=bins(x,policy["kind"],policy["cuts"])
    a=np.asarray(policy["bin_alpha"])[np.maximum(b,0)]
    a=np.where(b>=0,a,g)
    return g+policy["shrink"]*(a-g)

def evaluate(clips,p):
    grouped={}
    for sid,x,y in clips:
        pred=predict(x,p)[:,None]*x[:,0,None]*np.arange(1,H+1)
        e=np.abs(wrap((pred-y)*30)).mean(axis=0)
        grouped.setdefault(str(sid),[]).append(e)
    per={k:np.mean(v,axis=0) for k,v in grouped.items()}
    mean=np.mean(list(per.values()),axis=0)
    return {"mae_deg":float(mean[-1]),"per_horizon_mae_deg":mean.tolist(),
            "per_id_mae_deg":{k:float(v[-1]) for k,v in per.items()}}

def global_policy(a):
    return dict(kind=None,global_alpha=float(a))

def experiment(u,p,v):
    table,_=scores(u)
    ga=float(GRID[np.argmin(table[0])])
    policies={"fixed_025":global_policy(.25),"global_fitted":global_policy(ga)}
    probe_search={}
    for kind in KINDS:
        q=fit(u,kind,ga)
        candidates=[dict(q,shrink=s) for s in SHRINK]
        loss=[evaluate(p,c)["mae_deg"] for c in candidates]
        i=int(np.argmin(loss))
        policies[kind]=candidates[i]
        probe_search[kind]=dict(shrink=list(SHRINK),mae_deg=loss,selected=i)
    results={k:{"probe":evaluate(p,q),"validation":evaluate(v,q)} for k,q in policies.items()}
    selected=min(results,key=lambda k:results[k]["probe"]["mae_deg"])
    return policies,results,probe_search,selected

def load(manifest,root):
    import re
    m=json.loads(manifest.read_text())
    if m["revision"]!=REV or subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("wrong revision")
    seen=set(); hashes=set()
    for split,ids in SPLITS.items():
        rows=m["splits"][split]
        if len(rows)!=4*len(ids) or any(sum(int(r["subject"])==sid for r in rows)!=4 for sid in ids):
            raise ValueError("wrong split")
        for r in rows:
            path=r["path"]; sha=r["sha256"]
            if not valid_clip_path(path,int(r["subject"])) or not re.fullmatch("[0-9a-f]{64}",sha) or path in seen or sha in hashes:
                raise ValueError("bad or duplicate manifest entry")
            seen.add(path);hashes.add(sha)
    clips={}
    for split in ("train","validation"):
        clips[split]=[]
        for r in m["splits"][split]:
            p=(root/r["path"]).resolve()
            if not p.is_relative_to(root.resolve()) or digest(p)!=r["sha256"]: raise ValueError("hash mismatch")
            x,y=examples(*read_bvh(p))
            clips[split].append((int(r["subject"]),x,y))
    probe=set(SPLITS["train"][-4:])
    return ([c for c in clips["train"] if c[0] not in probe],
            [c for c in clips["train"] if c[0] in probe],clips["validation"])

def smoke():
    x=np.zeros((120,15));x[:,0]=1;x[:,11]=1
    x[:60,10]=-1;x[60:,10]=1
    y=np.zeros((120,H));y[60:]=np.arange(1,H+1)
    clips=[(1,x,y)]
    q=fit(clips,"signed_wedge",.25)
    assert evaluate(clips,q)["mae_deg"]<1e-9
    assert evaluate(clips,fit(clips,"unsigned_wedge",.25))["mae_deg"]>0
    x[:,11]=0
    assert np.allclose(predict(x,q),.25)
    print("context smoke passed; synthetic only")

def run(manifest,root,out):
    start=time.perf_counter()
    if out.exists(): raise FileExistsError(out)
    u,p,v=load(manifest,root)
    policies,results,search,chosen=experiment(u,p,v)
    out.mkdir(parents=True,exist_ok=False)
    (out/"policies.json").write_text(json.dumps(policies,indent=2))
    report=dict(experiment="M01-v3.2-contextual-ELT",manifest_sha256=digest(manifest),
        policy_sha256=digest(out/"policies.json"),test_read=False,actor_identity_and_rights_verified=False,
        status="exploratory_only",results=results,probe_search=search,selected_by_probe=chosen,
        elapsed_seconds=time.perf_counter()-start,cinematic_model_trained=False,
        phase_controller_used=False,scope="finite context decision tables; same information classical equivalent")
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",dict(status="inconclusive",scope="development_only",report_sha256=digest(out/"report.json")))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--manifest",type=Path);ap.add_argument("--root",type=Path);ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    if a.smoke: smoke()
    else:
        if not all((a.manifest,a.root,a.out)): ap.error("manifest, root, out required")
        run(a.manifest,a.root,a.out)
