"""M06 CPU: predictive framing on actual root-relative CMU motion.

Train on projected skeleton envelopes, not cinematographer labels. This is
camera composition research, not photorealistic video generation.
"""
import argparse,json,time
from pathlib import Path
import numpy as np
from .elt_quality_cpu import load,H
from .elt_m01_cpu import digest
from .elt_wisdom import append_wisdom

VIEWS={"front":np.array([[1.,0,0],[0,1.,0]]),
       "side":np.array([[0,0,1.],[0,1.,0]]),
       "oblique":np.array([[2**-.5,0,2**-.5],[0,1.,0]])}
ASPECTS={"vertical":9/16,"horizontal":16/9}
MARGINS=(0.,.10,.25,.50)
RIDGES=(.001,.01,.1)

def envelope(points,aspect):
    lo=points.min(axis=1);hi=points.max(axis=1)
    c=(lo+hi)/2
    half=np.maximum((hi[:,1]-lo[:,1])/2,(hi[:,0]-lo[:,0])/(2*aspect))
    return c,np.maximum(half,1e-8),lo,hi

def observation(row,view,aspect):
    base,bases,_,future,_=row
    xy=base@view.T
    # Targets are only the sampled horizons; intermediate motion is not certified.
    observed,csize,lo,hi=envelope(xy,aspect)
    actual=future.transpose(0,2,1,3).reshape(len(base),-1,3)@view.T
    center,size,_,_=envelope(np.concatenate([xy,actual],axis=1),aspect)
    v=bases[:,:,:,0]@view.T
    avg=bases[:,:,:,2]@view.T
    # Conservative current-frame extent is available at inference.
    shift=(center-observed)/csize[:,None]
    logsize=np.log(size/csize)
    loc=np.column_stack([np.ones(len(base)),observed/csize[:,None],
        (hi-lo)/csize[:,None],v.mean(axis=1)*30/csize[:,None],
        np.abs(v).mean(axis=1)*30/csize[:,None]])
    rel=np.column_stack([loc,avg.mean(axis=1)*30/csize[:,None],
        np.abs(v-avg).mean(axis=1)*30/csize[:,None],
        np.max(np.abs(v),axis=1)*30/csize[:,None]])
    y=np.column_stack([shift,logsize])
    return loc,rel,y,observed,csize,lo,hi,actual,xy

def project(c,s,lo,hi,aspect):
    # Guarantee containment of CURRENT joints only; not future frames.
    needed=np.maximum(np.maximum(abs(hi[:,0]-c[:,0]),abs(lo[:,0]-c[:,0]))/aspect,
                      np.maximum(abs(hi[:,1]-c[:,1]),abs(lo[:,1]-c[:,1])))
    return np.maximum(s,needed)

def measurements(o,aspect,w=None,rel=False,margin=0.):
    loc,rx,y,c,s,lo,hi,actual,xy=o
    if w is None:
        pred_c=c;pred_s=s*(1+margin)
    else:
        z=(rx if rel else loc)@w
        pred_c=c+np.clip(z[:,:2],-2,2)*s[:,None]
        pred_s=s*np.exp(np.clip(z[:,2],0,np.log(4)))*(1+margin)
    pred_s=project(pred_c,pred_s,lo,hi,aspect)
    half=pred_s[:,None]*np.array([aspect,1.])[None,:]
    normalized=np.abs(actual-pred_c[:,None,:])/half[:,None,:]
    exceed=np.maximum(normalized-1,0)
    current=np.abs(xy-pred_c[:,None,:])/half[:,None,:]
    optimal=s*np.exp(y[:,2])
    # 4x penalty for cropped joints vs excessive relative area. Editorial proxy.
    crop=np.any(normalized>1+1e-9,axis=2).mean(axis=1)
    over=np.maximum((pred_s/optimal)**2-1,0)
    shift=np.linalg.norm((pred_c-c)/s[:,None]-y[:,:2],axis=1)
    loss=4*crop+over+.1*shift
    return np.array([loss.mean(),crop.mean(),np.any(normalized>1+1e-9,axis=(1,2)).mean(),
        over.mean(),shift.mean(),exceed.mean(),np.any(current>1+1e-9,axis=2).mean()])

def groups(rows,view,aspect):
    return [(sid,observation(r,view,aspect)) for sid,r in rows]

def fit(rows,rel,lam):
    per={}
    for sid,o in rows:
        x=o[1 if rel else 0];y=o[2]
        per.setdefault(sid,[]).append((x.T@x/len(x),x.T@y/len(x)))
    a,b=(np.mean([np.mean([r[i] for r in c],axis=0) for c in per.values()],axis=0) for i in (0,1))
    return np.linalg.solve(a+lam*np.diag(np.maximum(np.diag(a),1e-9)),b)

def eval_rows(rows,aspect,w=None,rel=False,margin=0):
    per={}
    for sid,o in rows:per.setdefault(sid,[]).append(measurements(o,aspect,w,rel,margin))
    per={str(sid):np.mean(values,axis=0) for sid,values in per.items()}
    names=("editorial_loss","future_joint_crop_fraction","window_crop_fraction","excess_area_ratio",
           "center_error_normalized","mean_exceedance","current_joint_crop_fraction")
    return dict(zip(names,np.mean(list(per.values()),axis=0).tolist())),{sid:float(v[0]) for sid,v in per.items()}

def run(manifest,root,out,cap):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    u,p,v,short=load(manifest,root,cap)
    models={};results={}
    for vn,view in VIEWS.items():
        for an,aspect in ASPECTS.items():
            key=vn+"_"+an
            rows=[groups(r,view,aspect) for r in (u,p,v)]
            cells={}
            for margin in MARGINS:
                name="current_"+str(margin)
                cells[name]={"probe":eval_rows(rows[1],aspect,margin=margin)[0],
                             "validation":eval_rows(rows[2],aspect,margin=margin)[0]}
            for rel in (False,True):
                for lam in RIDGES:
                    w=fit(rows[0],rel,lam);model=("relations" if rel else "local")+"_"+str(lam)
                    models[key+"_"+model]=w
                    for margin in MARGINS:
                        name=model+"_margin_"+str(margin)
                        pm,_=eval_rows(rows[1],aspect,w,rel,margin)
                        vm,per=eval_rows(rows[2],aspect,w,rel,margin)
                        cells[name]={"probe":pm,"validation":vm,"validation_per_id_loss":per}
            best=min(cells,key=lambda k:cells[k]["probe"]["editorial_loss"])
            baseline=min((k for k in cells if k.startswith("current_")),key=lambda k:cells[k]["probe"]["editorial_loss"])
            results[key]={"selected_by_probe":best,"baseline_by_probe":baseline,"cells":cells}
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"camera_weights.npz",**models)
    report=dict(experiment="ELT-M06-predictive-camera-CPU-v0.1",manifest_sha256=digest(manifest),
        views=list(VIEWS),aspects=ASPECTS,cap=cap,short_clips_excluded=short,
        horizons_frames=H.tolist(),test_read=False,actor_identity_and_rights_verified=False,
        scope="real CMU root-relative trajectories; orthographic crop-envelope proxy at sampled horizons",
        results=results,checkpoint_sha256=digest(out/"camera_weights.npz"),
        elapsed_seconds=time.perf_counter()-start,phase_controller_used=False,
        same_information_classical_equivalent=True,cinematic_model_trained=False,
        limitations=["no camera operator labels","not perspective camera or mesh","no root translation","no continuous temporal camera path","no all-frame future containment certificate","reused development validation"])
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",dict(status="inconclusive",scope="development_only",report_sha256=digest(out/"report.json")))
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
    for name,r in results.items():
        for k in ("baseline_by_probe","selected_by_probe"):
            method=r[k];print(name,k,method,json.dumps(r["cells"][method]["validation"]))

def smoke():
    from .elt_quality_cpu import features
    t=np.arange(120)/30;q=np.zeros((120,3,3))
    q[:,1,0]=np.cos(t);q[:,1,1]=np.sin(t);q[:,2]=2*q[:,1]
    r=features(q,[-1,0,1],32)
    o=observation(r,VIEWS["front"],9/16)
    rows=[(1,o),(2,o)]
    for rel in (False,True):
        w=fit(rows,rel,.01);m,_=eval_rows(rows,9/16,w,rel,.1)
        assert all(np.isfinite(list(m.values()))) and m["current_joint_crop_fraction"]==0
    print("camera smoke passed; synthetic trajectory only")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true")
    p.add_argument("--manifest",type=Path);p.add_argument("--root",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--cap",type=int,default=96)
    a=p.parse_args()
    if a.smoke:smoke()
    else:
        if not all((a.manifest,a.root,a.out)) or not 32<=a.cap<=256:p.error("manifest, root, out, cap 32..256 required")
        run(a.manifest,a.root,a.out,a.cap)
