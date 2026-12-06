"""M04 CPU: learn a reduced membrane basis from numerical simulations.

Pinned rectangular sheet, transverse displacement only. No real fabric
calibration, garment contact, drape or photorealistic rendering claim.
"""
import argparse,json,time,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from .elt_m01_cpu import digest
from .elt_wisdom import append_wisdom

N=24
DT=1/120
STEPS=480
RANKS=(8,16,32,64)

def lap(q):
    a=np.pad(q,((1,1),(1,1)))
    return a[:-2,1:-1]+a[2:,1:-1]+a[1:-1,:-2]+a[1:-1,2:]-4*q

def case(seed,steps=STEPS,n=N):
    rng=np.random.default_rng(seed)
    k=float(rng.uniform(70,220));d=float(rng.uniform(.5,2.))
    xy=np.linspace(-1,1,n+2)[1:-1];x,y=np.meshgrid(xy,xy,indexing="ij")
    # Two spatial force patches driven by new, deterministic temporal phases.
    patches=[];amplitudes=[];freq=[];phase=[]
    for _ in range(2):
        cx,cy=rng.uniform(-.65,.65,2);width=rng.uniform(.12,.4)
        patches.append(np.exp(-((x-cx)**2+(y-cy)**2)/(2*width**2)).ravel())
        amplitudes.append(rng.uniform(.6,2.));freq.append(rng.uniform(.5,2.5));phase.append(rng.uniform(0,2*np.pi))
    t=np.arange(steps)*DT
    signal=np.sin(2*np.pi*t[:,None]*freq+phase)*amplitudes
    return k,d,signal@np.array(patches)

def full(c,n=N):
    k,d,force=c;q=np.zeros((n,n));v=q.copy();out=[]
    for f in force:
        v+=DT*(k*lap(q)-d*v+f.reshape(n,n));q+=DT*v
        out.append(q.ravel().copy())
    return np.array(out)

def sine_basis(n,rank):
    x=np.arange(1,n+1)
    order=sorted(((i,j) for i in x for j in x),key=lambda ij:4-2*np.cos(ij[0]*np.pi/(n+1))-2*np.cos(ij[1]*np.pi/(n+1)))
    return np.stack([(2/(n+1)*np.outer(np.sin(i*np.pi*x/(n+1)),np.sin(j*np.pi*x/(n+1)))).ravel() for i,j in order[:rank]],axis=1)

def learned_basis(train,rank):
    # Uncentered POD: zero displacement is the fixed rest configuration.
    snapshots=np.concatenate([q[::4] for q in train],axis=0)
    _,vec=np.linalg.eigh(snapshots.T@snapshots/len(snapshots))
    return vec[:,-rank:][:,::-1].copy()

def operator(B,n):
    return B.T@np.stack([lap(b.reshape(n,n)).ravel() for b in B.T],axis=1)

def reduced(c,B,L):
    k,d,force=c;f=force@B;r=B.shape[1]
    q=np.zeros(r);v=q.copy();out=[]
    for a in f:
        v+=DT*(k*(L@q)-d*v+a);q+=DT*v;out.append(q.copy())
    return np.array(out)@B.T

def errors(y,p,n):
    err=float(np.sqrt(np.mean((p-y)**2)));scale=max(float(np.sqrt(np.mean(y*y))),1e-12)
    # Spatial slope fidelity: use the same pinned boundary for both.
    def slope(a):
        z=np.pad(a.reshape(-1,n,n),((0,0),(1,1),(1,1)))
        return np.diff(z,axis=1),np.diff(z,axis=2)
    a,b=slope(p);c,d=slope(y)
    slope_err=np.sqrt((np.mean((a-c)**2)+np.mean((b-d)**2))/2)
    slope_scale=max(float(np.sqrt((np.mean(c*c)+np.mean(d*d))/2)),1e-12)
    return {"relative_rmse":err/scale,"relative_slope_rmse":float(slope_err/slope_scale),
        "peak_absolute_error":float(np.max(abs(p-y)))}

def render_comparison(path,truth,pred,n,scale):
    # 4s diagnostic at 30 fps, two shaded wire meshes. Fixed normalization.
    w,h=960,540
    proc=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r","30","-i","pipe:0","-an","-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(path)],stdin=subprocess.PIPE)
    try:
        for a,b in zip(truth[::4],pred[::4]):
            im=Image.new("RGB",(w,h),"#101012");draw=ImageDraw.Draw(im)
            for z,cx,label,col in ((a,240,"Simulacion completa",(226,232,240)),(b,720,"Modelo reducido",(15,191,176))):
                grid=np.pad(z.reshape(n,n),1);m=n+2
                x,y=np.meshgrid(np.linspace(-1,1,m),np.linspace(-1,1,m),indexing="ij")
                px=cx+115*(x-y);py=285+58*(x+y)-95*grid/scale
                draw.text((cx,40),label,fill="white",anchor="mt")
                for i in range(m):
                    draw.line(list(zip(px[i],py[i])),fill=col,width=1)
                    draw.line(list(zip(px[:,i],py[:,i])),fill=col,width=1)
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=120)!=0:raise RuntimeError("FFmpeg failed")
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries","stream=codec_name,width,height,nb_read_frames","-of","json",str(path)],text=True))
    subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(path),"-f","null","-"],check=True)
    stream=info["streams"][0]
    if stream["codec_name"]!="h264" or int(stream["nb_read_frames"])!=len(truth[::4]):raise RuntimeError("bad video")
    return {"sha256":digest(path),"frames":int(stream["nb_read_frames"]),"decoded":True,"resolution":[w,h]}

def run(out,video):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    # Split by forcing/material seed; final seeds 300..305 are not generated.
    train=[full(case(s)) for s in range(100,112)]
    cases=[case(s) for s in range(200,206)]
    full_start=time.perf_counter()
    truth=[full(c) for c in cases]
    full_rollout_seconds=time.perf_counter()-full_start
    B0=learned_basis(train,max(RANKS));results={};weights={}
    for r in RANKS:
        for name,B in (("sine",sine_basis(N,r)),("pod",B0[:,:r])):
            L=operator(B,N);key=f"{name}_{r}"
            start_eval=time.perf_counter()
            preds=[reduced(c,B,L) for c in cases]
            seconds=time.perf_counter()-start_eval
            m=[errors(y,p,N) for y,p in zip(truth,preds)]
            results[key]={"metrics":{k:float(np.mean([x[k] for x in m])) for k in m[0]},
                "per_case":m,"rollout_seconds_including_projection_and_reconstruction":seconds,
                "state_dimension":r,"basis_elements":int(B.size),"operator_elements":int(L.size)}
            weights[key+"_basis"]=B;weights[key+"_operator"]=L
    # Smallest POD/sine candidate meeting predeclared fidelity, otherwise no promotion.
    eligible=[k for k,v in results.items() if v["metrics"]["relative_rmse"]<=.05 and v["metrics"]["relative_slope_rmse"]<=.10]
    chosen=min(eligible,key=lambda k:(results[k]["state_dimension"],results[k]["metrics"]["relative_rmse"])) if eligible else None
    diagnostic=chosen or min(results,key=lambda k:results[k]["metrics"]["relative_rmse"])
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"membrane_weights.npz",**weights)
    video_report=None
    if video:
        B=weights[diagnostic+"_basis"];p=reduced(cases[0],B,weights[diagnostic+"_operator"])
        video_report=render_comparison(out/"membrane_comparison.mp4",truth[0],p,N,max(float(np.max(abs(truth[0]))),1e-6))
    report={"experiment":"ELT-M04-membrane-ROM-CPU-v0.1","grid_interior":[N,N],"simulation_hz":120,
        "train_cases":12,"probe_cases":6,"reserved_seeds_generated":False,"steps_per_case":STEPS,
        "scope":"simulated pinned linear membrane, transverse motion only","results":results,
        "full_rollout_seconds":full_rollout_seconds,"full_state_dimension":N*N,
        "timing_scope":"single run, includes force projection and reconstruction for reduced model, excludes basis fit; no speedup certificate",
        "selected_by_probe":chosen,"diagnostic_model":diagnostic,"video":video_report,
        "checkpoint_sha256":digest(out/"membrane_weights.npz"),"elapsed_seconds":time.perf_counter()-start,
        "same_information_classical_equivalent":True,"phase_controller_used":False,"cinematic_model_trained":False,
        "limitations":["no real material measurements","no cloth folding, gravity drape or contact","linear model","probe selection not independent validation","POD is classical; no exclusive QAF advantage"]}
    (out/"report.json").write_text(json.dumps(report,indent=2))
    append_wisdom(out/"wisdom.jsonl",{"status":"inconclusive","scope":"numerical_simulation","report_sha256":digest(out/"report.json")})
    print(json.dumps(report,indent=2))

def smoke():
    n=6;c=case(1,80,n);y=full(c,n);B=sine_basis(n,n*n)
    assert np.max(abs(B.T@B-np.eye(n*n)))<1e-10
    p=reduced(c,B,operator(B,n))
    assert errors(y,p,n)["relative_rmse"]<1e-10
    assert np.isfinite(learned_basis([y],4)).all()
    print("membrane full/reduced equivalence smoke passed")

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--smoke",action="store_true");a.add_argument("--out",type=Path);a.add_argument("--video",action="store_true");v=a.parse_args()
    if v.smoke:smoke()
    elif v.out:run(v.out,v.video)
    else:a.error("--out required")
