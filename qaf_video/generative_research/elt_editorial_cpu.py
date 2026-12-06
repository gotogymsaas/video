"""M09/M11 CPU: measured motion-graph keyframes and speech-duration planning.

Development only. No neural synthesis, perceptual labels or production approval.
"""
import argparse,json,time,subprocess,re
from pathlib import Path
import numpy as np
from .elt_m01_cpu import REV,SPLITS,valid_clip_path,digest
from .elt_spatial_cpu import fk
from .elt_speech_timing_cpu import load as speech_load,sha
from ..communication_research import simplify_series
from .elt_wisdom import append_wisdom

EPS=.025
FRAMES=60
ARCHIVE="03721aa7b6b7fe1dd309a0c545cbef4898fac99ed811f4e1769b2fc16bb7eb70"
INDEX="f63a42d4cb186c59dd4d011154c9a8142424b5aa571d80b4c9e7ee510949d249"

def motion_rows(manifest,root):
    m=json.loads(manifest.read_text())
    if m["revision"]!=REV or subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV:raise ValueError("wrong corpus revision")
    seen=set();hashes=set()
    for part,ids in SPLITS.items():
        rows=m["splits"][part]
        if len(rows)!=4*len(ids) or any(sum(int(r["subject"])==sid for r in rows)!=4 for sid in ids):raise ValueError("wrong split")
        for r in rows:
            path=r["path"];h=r["sha256"]
            if not valid_clip_path(path,int(r["subject"])) or not re.fullmatch("[0-9a-f]{64}",h) or path in seen or h in hashes:raise ValueError("bad manifest")
            seen.add(path);hashes.add(h)
    data={}
    for part in ("train","validation"):
        data[part]=[]
        for r in m["splits"][part]:
            p=(root/r["path"]).resolve()
            if not p.is_relative_to(root.resolve()) or digest(p)!=r["sha256"]:raise ValueError("hash mismatch")
            world,_,_=fk(p.read_text())
            q=world-world[:,:1]
            # RMS joint speed in normalized skeleton units/s, from actual samples.
            v=30*np.sqrt(np.mean(np.sum(np.diff(q,axis=0)**2,axis=-1),axis=1))
            if len(v)<FRAMES:continue
            starts=np.unique(np.linspace(0,len(v)-FRAMES,min(4,len(v)-FRAMES+1),dtype=int))
            for start in starts:data[part].append((int(r["subject"]),v[start:start+FRAMES]))
    probe=set(SPLITS["train"][-4:])
    return [r for r in data["train"] if r[0] not in probe],[r for r in data["train"] if r[0] in probe],data["validation"]

def feats(y):
    # Offline graph: all supplied samples available, no future prediction claim.
    d=np.diff(y);dd=np.diff(d)
    return np.array([1.,np.std(y),np.mean(abs(d)),np.max(abs(d)),np.mean(abs(dd)),np.max(abs(dd))])

def uniform(y,k):
    return np.unique(np.rint(np.linspace(0,len(y)-1,k)).astype(int))

def error(y,idx):
    t=np.arange(len(y));return float(np.max(abs(y-np.interp(t,idx,y[idx]))))

def adaptive(y):
    return np.array(simplify_series(np.arange(len(y)),y,EPS,preserve_extrema=False)["indices"],int)

def smallest_uniform(y):
    for k in range(2,len(y)+1):
        i=uniform(y,k)
        if error(y,i)<=EPS+1e-12:return i
    raise ArithmeticError("full signal must fit")

def graph_fit(rows):
    per={}
    for sid,y in rows:
        x=feats(y);k=len(smallest_uniform(y))
        per.setdefault(sid,[]).append((np.outer(x,x),x*k))
    a,b=(np.mean([np.mean([z[i] for z in v],axis=0) for v in per.values()],axis=0) for i in (0,1))
    return np.linalg.solve(a+.01*np.diag(np.maximum(np.diag(a),1e-9)),b)

def graph_eval(rows,w):
    grouped={}
    for sid,y in rows:
        raw=uniform(y,int(np.clip(np.ceil(feats(y)@w),2,len(y))))
        safe=raw
        # Verify and fall back to adaptive reference, no fabricated certificate.
        if error(y,raw)>EPS+1e-12:safe=adaptive(y)
        choices={"uniform_10":uniform(y,10),"uniform_exact":smallest_uniform(y),
                 "adaptive":adaptive(y),"learned_proposal":raw,"learned_guarded":safe}
        grouped.setdefault(sid,[]).append({k:[len(i),error(y,i),float(error(y,i)>EPS+1e-12)] for k,i in choices.items()})
    return {k:dict(zip(("mean_keyframes","mean_max_sample_error","violation_fraction"),
        np.mean([np.mean([z[k] for z in v],axis=0) for v in grouped.values()],axis=0).tolist()))
        for k in next(iter(grouped.values()))[0]}

def speech_experiment(index,archive):
    if sha(index)!=INDEX or sha(archive)!=ARCHIVE:raise ValueError("unexpected speech corpus")
    rows,skipped=speech_load(index,archive,200)
    # deterministic subdivision of original development train by record hash,
    # not speaker-independent. No reserved audio is decoded.
    train=sorted(rows["train"],key=lambda r:r[3])
    fit=train[:140];cal=train[140:];probe=rows["probe"]
    models={};result={}
    for name,k in (("length",2),("context",7),("interactions",10)):
        x=np.array([r[0][:k] for r in fit]);y=np.array([r[1] for r in fit])
        w=np.linalg.solve(x.T@x+.1*np.eye(k),x.T@y)
        def predict(rs):return np.clip(np.array([r[0][:k] for r in rs])@w,.25,30)
        c=predict(cal);cy=np.array([r[1] for r in cal])
        # finite-sample one-sided calibration, conditional on exchangeability;
        # speakers not disjoint, so coverage is measured, not certified.
        residual=np.sort(cy-c);rank=min(len(residual)-1,int(np.ceil((len(residual)+1)*.9))-1)
        pad=max(0.,float(residual[rank]))
        p=predict(probe);t=np.array([r[1] for r in probe])
        for suffix,margin in (("fixed_0.5",.5),("calibrated",pad)):
            slot=p+margin
            result[name+"_"+suffix]={"coverage":float(np.mean(slot>=t)),
                "mean_unused_seconds":float(np.mean(np.maximum(slot-t,0))),
                "mean_overrun_seconds":float(np.mean(np.maximum(t-slot,0))),
                "pad_seconds":margin,"mae_seconds":float(np.mean(abs(p-t)))}
        models[name]=w
    return models,result,{"fit":len(fit),"calibration":len(cal),"probe":len(probe),"skipped":skipped}

def run(manifest,root,index,archive,out):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    u,p,v=motion_rows(manifest,root)
    if min(map(len,(u,p,v)))<10:raise ValueError("insufficient development windows")
    w=graph_fit(u);g={"probe":graph_eval(p,w),"validation":graph_eval(v,w)}
    sw,sm,counts=speech_experiment(index,archive)
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"editorial_weights.npz",graph=w,**{"speech_"+k:a for k,a in sw.items()})
    report={"experiment":"ELT-M09-M11-editorial-CPU-v0.1","manifest_sha256":digest(manifest),
        "motion_test_read":False,"reserved_audio_read":False,"speaker_identity_verified":False,
        "actor_identity_and_rights_verified":False,"motion_windows":{"fit":len(u),"probe":len(p),"validation":len(v)},
        "motion_ids":{"fit":len({s for s,_ in u}),"probe":len({s for s,_ in p}),"validation":len({s for s,_ in v})},
        "graph_tolerance":EPS,"graph_metrics":g,"speech_counts":counts,"speech_slot_metrics":sm,
        "checkpoint_sha256":digest(out/"editorial_weights.npz"),"elapsed_seconds":time.perf_counter()-start,
        "scope":"real CMU-derived scalar graph interpolation and real speech-duration slot planning; no human labels",
        "phase_controller_used":False,"cinematic_model_trained":False,"same_information_classical_equivalent":True,
        "limitations":["sample-only graph bound, not continuous signal or pixel accuracy","offline graph, all samples available","speech split not speaker-independent","narrative timing only, not story quality","reused development data"]}
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_only","report_sha256":digest(out/"report.json")})
    print(json.dumps(report,indent=2))

def smoke():
    t=np.linspace(0,4*np.pi,60)
    rows=[(1,np.sin(t)*.1),(2,np.cos(t)*.1)]
    w=graph_fit(rows);m=graph_eval(rows,w)
    assert m["adaptive"]["violation_fraction"]==0
    assert m["learned_guarded"]["violation_fraction"]==0
    assert m["uniform_exact"]["violation_fraction"]==0
    print("editorial graph smoke passed; synthetic only")

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--smoke",action="store_true")
    for name in ("manifest","root","index","archive","out"):a.add_argument("--"+name,type=Path)
    v=a.parse_args()
    if v.smoke:smoke()
    elif all((v.manifest,v.root,v.index,v.archive,v.out)):run(v.manifest,v.root,v.index,v.archive,v.out)
    else:a.error("manifest, root, index, archive, out required")
