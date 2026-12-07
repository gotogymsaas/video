"""M12 CPU: compact neural raster prediction on rendered real CMU trajectories.
Not natural RGB video, a foundation model, or a physical renderer. No PyTorch/GPU.
"""
import argparse,json,time,resource,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from .elt_quality_cpu import load,H,project
from .elt_m01_cpu import digest
from .elt_wisdom import append_wisdom

QUALITY_SHA="8cd7c2027e811709514bac4f084f20453fcae73622152264447ebacf99847b71"
METHODS=("persist","velocity_tree","quality_tree","linear_quality","mlp_blind","mlp_velocity","mlp_quality")

def raster(q,parents,size):
    # Fixed orthographic camera, centered on root. Supersampling.
    a=Image.new("L",(size*2,size*2),0);d=ImageDraw.Draw(a)
    x=(.866*q[:,0]-.5*q[:,2])*(size*2)*1.0+size
    y=-q[:,1]*(size*2)*1.0+size
    xy=list(zip(x,y))
    for j,p in enumerate(parents):
        if p>=0:d.line([xy[p],xy[j]],fill=255,width=max(2,size//16))
    return np.asarray(a.resize((size,size),Image.Resampling.LANCZOS),dtype=np.float32)/255

def frames(row,w,size):
    base,x,_,future,parents=row
    kin=np.repeat(base[:,:,None,:],len(H),axis=2)
    kin[:,1:]+=x[:,:,:,0][:,:,None,:]*H[None,None,:,None]*.25
    kin=project(kin,base,parents)
    pred=np.repeat(base[:,:,None,:],len(H),axis=2)
    pred[:,1:]+=np.einsum("njcb,bh->njhc",x[:,:,:,:len(w)],w)
    pred=project(pred,base,parents)
    for i in range(len(base)):
        a=raster(base[i],parents,size)
        b=np.stack([raster(kin[i,:,h],parents,size) for h in range(len(H))])
        c=np.stack([raster(pred[i,:,h],parents,size) for h in range(len(H))])
        y=np.stack([raster(future[i,:,h],parents,size) for h in range(len(H))])
        yield np.repeat(a[None],len(H),axis=0),b,c,y

def features(a,b):
    def patch(x):
        p=np.pad(x,((0,0),(1,1),(1,1)))
        return np.lib.stride_tricks.sliding_window_view(p,(3,3),axis=(1,2)).reshape(-1,9)
    h=np.broadcast_to((H/30).astype(np.float32)[:,None,None],a.shape).reshape(-1,1)
    return np.column_stack([patch(a),patch(b),h]).astype(np.float32)

def sampled(rows,w,size):
    rng=np.random.default_rng(901);xs={k:[] for k in ("blind","velocity","quality")};ys=[]
    for sid,row in rows:
        for a,b,c,y in frames(row,w,size):
            flat=y.ravel()
            # Same target-based sampling for all models; evaluation uses all pixels.
            ids=rng.integers(0,len(flat),256)
            fg=np.flatnonzero(flat>.15)
            if len(fg):ids=np.r_[ids,rng.choice(fg,128,replace=True)]
            ys.append(flat[ids])
            for k,g in (("blind",a),("velocity",b),("quality",c)):
                xs[k].append(features(a,g)[ids])
    return {k:np.concatenate(v) for k,v in xs.items()},np.concatenate(ys)

def sigmoid(x):return 1/(1+np.exp(-np.clip(x,-30,30)))

def fit_mlp(x,y,steps,seed=22):
    # Shared architecture and minibatches across conditioning arms.
    rng=np.random.default_rng(seed);d=x.shape[1];width=24
    W=rng.normal(0,.15,(d,width)).astype(np.float32);b=np.zeros(width,np.float32)
    V=rng.normal(0,.15,width).astype(np.float32);c=np.float32(-1.5)
    params=[W,b,V,np.array(c)];m=[np.zeros_like(p) for p in params];v=[np.zeros_like(p) for p in params]
    log=[]
    for k in range(1,steps+1):
        idx=rng.integers(0,len(y),512);xx=x[idx];yy=y[idx]
        W,b,V,c=params
        z=np.tanh(xx@W+b);p=sigmoid(z@V+c)
        e=(p-yy)*2/len(yy);g=e*p*(1-p)
        dz=g[:,None]*V[None,:]*(1-z*z)
        grads=[xx.T@dz,dz.sum(axis=0),z.T@g,np.array(g.sum(),dtype=np.float32)]
        for j,grad in enumerate(grads):
            m[j]=.9*m[j]+.1*grad;v[j]=.999*v[j]+.001*grad*grad
            params[j]-=.003*(m[j]/(1-.9**k))/(np.sqrt(v[j]/(1-.999**k))+1e-8)
        if k in (1,steps):log.append(float(np.mean((p-yy)**2)))
    return params,log

def predict(x,p):
    W,b,V,c=p
    return sigmoid(np.tanh(x@W+b)@V+c)

def infer(a,b,c,models):
    f=features(a,c)
    return {"persist":a,"velocity_tree":b,"quality_tree":c,
       "linear_quality":np.clip(np.column_stack([f,np.ones(len(f),np.float32)])@models["linear"],0,1).reshape(a.shape),
       "mlp_blind":predict(features(a,a),models["blind"]).reshape(a.shape),
       "mlp_velocity":predict(features(a,b),models["velocity"]).reshape(a.shape),
       "mlp_quality":predict(f,models["quality"]).reshape(a.shape)}

def measure(p,y):
    # All pixels; per-horizon sample-space metrics.
    mse=np.mean((p-y)**2,axis=(1,2))
    iou=np.sum(np.minimum(p,y),axis=(1,2))/np.maximum(np.sum(np.maximum(p,y),axis=(1,2)),1e-8)
    delta=np.mean(abs(np.diff(p,axis=0)-np.diff(y,axis=0)),axis=(1,2))
    return np.r_[mse,iou,delta]

def evaluate(rows,w,size,models):
    per={}
    for sid,row in rows:
        acc=[]
        for a,b,c,y in frames(row,w,size):
            acc.append([measure(p,y) for p in infer(a,b,c,models).values()])
        per.setdefault(sid,[]).append(np.mean(acc,axis=0))
    z=np.mean([np.mean(v,axis=0) for v in per.values()],axis=0)
    return {k:{"mse_by_horizon":m[:4].tolist(),"soft_iou_by_horizon":m[4:8].tolist(),
               "temporal_difference_mae":m[8:].tolist(),"mean_soft_iou":float(m[4:8].mean())}
            for k,m in zip(METHODS,z)}

def diagnostic(path,row,w,size,models,method):
    a,b,c,y=next(frames(row,w,size));p=infer(a,b,c,models)[method]
    # Four separate sampled horizons held for one second each, not continuous motion.
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        for h in range(4):
            im=Image.new("RGB",(960,540),"#101012");draw=ImageDraw.Draw(im)
            draw.text((480,50),f"M12 | horizon {H[h]}/30 s | discrete samples",fill="white",anchor="mt")
            for i,(z,label) in enumerate(((a[h],"Observed"),(c[h],"Structural guide"),(p[h],method),(y[h],"Reference future"))):
                panel=Image.fromarray(np.uint8(np.clip(z,0,1)*255)).resize((220,220),Image.Resampling.NEAREST).convert("RGB")
                im.paste(panel,(10+i*240,130))
                draw.text((120+i*240,365),label,fill="white",anchor="mt")
            draw.text((480,475),"Rasterized CMU skeletons | not photorealistic video",fill="white",anchor="mt")
            im.save(d/f"{h:02d}.png")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-framerate","1","-i",str(d/"%02d.png"),
            "-vf","fps=30","-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(path)],check=True,timeout=120)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries","stream=codec_name,width,height,nb_read_frames","-of","json",str(path)],text=True))
    stream=info["streams"][0]
    subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(path),"-f","null","-"],check=True,timeout=120)
    if stream["codec_name"]!="h264" or int(stream["nb_read_frames"])!=120:raise ValueError("diagnostic video failed")
    return {"sha256":digest(path),"frames":120,"resolution":[960,540],"decoded":True,"scope":"four sampled horizons held one second each"}

def run(manifest,root,quality,out,cap,size,steps,video):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    if digest(quality)!=QUALITY_SHA:raise ValueError("quality checkpoint hash mismatch")
    with np.load(quality,allow_pickle=False) as z:w=z["local_0.01_tree"]
    if w.shape!=(4,4) or not np.isfinite(w).all():raise ValueError("invalid guide")
    u,p,v,short=load(manifest,root,cap)
    x,y=sampled(u,w,size);models={};logs={}
    a=np.column_stack([x["quality"],np.ones(len(y),np.float32)]).astype(np.float64)
    models["linear"]=np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@y).astype(np.float32)
    for key in ("blind","velocity","quality"):
        models[key],logs[key]=fit_mlp(x[key],y,steps)
    probe=evaluate(p,w,size,models);validation=evaluate(v,w,size,models)
    best=max(probe,key=lambda k:probe[k]["mean_soft_iou"])
    best_neural=max((k for k in probe if k.startswith("mlp_")),key=lambda k:probe[k]["mean_soft_iou"])
    out.mkdir(parents=True,exist_ok=False)
    weights={"linear":models["linear"]}
    for k in ("blind","velocity","quality"):
        weights.update({k+"_"+str(i):a for i,a in enumerate(models[k])})
    np.savez_compressed(out/"raster_weights.npz",**weights)
    vid=diagnostic(out/"raster_comparison.mp4",p[0][1],w,size,models,best_neural) if video else None
    r={"experiment":"ELT-M12-neural-raster-CPU-v0.1","manifest_sha256":digest(manifest),"guide_sha256":QUALITY_SHA,
        "size":size,"horizons_frames":H.tolist(),"cap":cap,"training_pixels":len(y),"steps_per_neural_arm":steps,
        "parameters_per_neural_arm":(19*24+24+24+1),"loss_first_last":logs,
        "short_clips_excluded":short,"probe":probe,"validation":validation,"selected_by_probe":best,
        "best_neural_by_probe":best_neural,"video":vid,"checkpoint_sha256":digest(out/"raster_weights.npz"),
        "elapsed_seconds":time.perf_counter()-start,"peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "test_read":False,"actor_identity_and_rights_verified":False,"phase_controller_used":False,
        "cinematic_model_trained":False,"neural_weights_trained":True,"same_information_classical_equivalent":True,
        "limitations":["synthetic raster of real motion, not natural video","fixed orthographic camera, clipping possible","four discrete horizons, no continuous generated motion","guide carries additional motion history vs blind arm","same-guide linear control","single seed, reused development data","no perceptual labels"]}
    (out/"report.json").write_text(json.dumps(r,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"development_only","report_sha256":digest(out/"report.json")})
    print(json.dumps(r,indent=2))

def smoke():
    a=np.zeros((4,16,16),np.float32);a[:,3:8,4:9]=1
    x=features(a,a);y=a.ravel()
    assert x.shape==(1024,19)
    p,_=fit_mlp(x,y,10)
    assert np.isfinite(predict(x,p)).all()
    assert np.allclose(measure(a,a),np.r_[np.zeros(4),np.ones(4),np.zeros(3)])
    print("M12 neural raster smoke passed; synthetic fixture only")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true")
    for k in ("manifest","root","quality","out"):p.add_argument("--"+k,type=Path)
    p.add_argument("--cap",type=int,default=16);p.add_argument("--size",type=int,choices=(32,64),default=32)
    p.add_argument("--steps",type=int,default=400);p.add_argument("--video",action="store_true")
    a=p.parse_args()
    if a.smoke:smoke()
    elif all((a.manifest,a.root,a.quality,a.out)) and 8<=a.cap<=32 and 20<=a.steps<=2000:
        run(a.manifest,a.root,a.quality,a.out,a.cap,a.size,a.steps,a.video)
    else:p.error("manifest, root, quality, out and bounded cap/steps required")
