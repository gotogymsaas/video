#!/usr/bin/env python3
"""QAF Efficient Generative Intelligence: matched CPU proxy tests, no cinematic equivalence claim."""
import argparse,json,time,platform,hashlib,os
from pathlib import Path
import numpy as np
from scipy.fft import dctn,idctn
from scipy.ndimage import zoom
from scipy.linalg import solve
def mse(a,b):return float(np.mean((a-b)**2))
def tm(fn):
    t=time.perf_counter();r=fn();return r,time.perf_counter()-t
def fit(x,y,alpha=.01):
    return solve(x.T@x+alpha*np.eye(x.shape[1]),x.T@y,assume_a="pos")
def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def psnr(m):return float(-10*np.log10(max(m,1e-15)))
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--data",required=True,type=Path);ap.add_argument("--out",required=True,type=Path);a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    d=np.load(a.data,allow_pickle=False)
    tr=d["train_rgb"].astype(np.float64);te=d["test_rgb"].astype(np.float64)
    xtr=d["train_params"];xte=d["test_params"]
    n,h,w,c=tr.shape; y=tr.reshape(n,-1); yt=te.reshape(len(te),-1)
    results={}
    # E01: exact same training operations, repeated CPU; CUDA only if actually available.
    import torch
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    def run_device(device):
        torch.manual_seed(42)
        m=torch.nn.Sequential(torch.nn.Linear(6,32),torch.nn.Tanh(),torch.nn.Linear(32,3))
        m=m.to(device); xx=torch.tensor(xtr,dtype=torch.float32,device=device);yy=torch.tensor(tr.mean((1,2)),dtype=torch.float32,device=device)
        opt=torch.optim.SGD(m.parameters(),lr=.1)
        if device=="cuda":torch.cuda.synchronize()
        t=time.perf_counter()
        for _ in range(80):
            opt.zero_grad();loss=((m(xx)-yy)**2).mean();loss.backward();opt.step()
        if device=="cuda":torch.cuda.synchronize()
        elapsed=time.perf_counter()-t
        with torch.no_grad():pred=m(torch.tensor(xte,dtype=torch.float32,device=device)).cpu().numpy()
        return {"train_s":elapsed,"test_mse":mse(pred,te.mean((1,2))),"parameters":sum(p.numel() for p in m.parameters()),"predictions":pred}
    cpu=run_device("cpu");cpu2=run_device("cpu")
    results["E01"]={"cpu":{k:v for k,v in cpu.items() if k!="predictions"},"cpu_repeat_max_abs":float(np.max(np.abs(cpu["predictions"]-cpu2["predictions"]))),"gpu_available":torch.cuda.is_available(),"gpu":None}
    if torch.cuda.is_available():
        gpu=run_device("cuda");results["E01"]["gpu"]={k:v for k,v in gpu.items() if k!="predictions"}
        results["E01"]["cpu_gpu_max_abs"]=float(np.max(np.abs(cpu["predictions"]-gpu["predictions"])))
    # E02: same 64 coefficient budget, orthogonal fixed DCT vs learned PCA (basis storage extra).
    k=64;mu=y.mean(0)
    (_,sv,vt),ts=tm(lambda:np.linalg.svd(y-mu,full_matrices=False))
    basis=vt[:k];pr,pt=tm(lambda:((yt-mu)@basis.T)@basis+mu)
    coeff=dctn(te,axes=(1,2),norm="ortho");mask=np.zeros((h,w),bool)
    order=sorted([(i+j,i,j) for i in range(h) for j in range(w)])
    # equal total scalar coefficients including channels: 21*3=63 vs PCA64
    for _,i,j in order[:k//3]:mask[i,j]=True
    rec,dt=tm(lambda:idctn(coeff*mask[None,:,:,None],axes=(1,2),norm="ortho"))
    results["E02"]={"pca_coeff":k,"dct_coeff":int(mask.sum()*c),"full_coeff":h*w*c,"pca_fit_s":ts,"pca_reconstruct_s":pt,"dct_inverse_s":dt,"pca_mse":mse(pr,yt),"dct_mse":mse(rec,te),"pca_basis_values":int(basis.size+mu.size)}
    # E03: physical low fidelity renderer with train-derived mean texture; same state & ridge features.
    yy,xx=np.mgrid[-1:1:complex(h),-1:1:complex(w)]
    color=tr[d["train_mask"]].mean(0)
    def prior(params):
        out=[]
        for cx,cy,r,lx,ly,lz in params:
            nx=(xx-cx)/r;ny=(yy-cy)/r;inside=nx*nx+ny*ny<=1;nz=np.sqrt(np.maximum(0,1-nx*nx-ny*ny))
            light=np.maximum(0,nx*lx+ny*ly+nz*lz)
            out.append(np.where(inside[...,None],color*(.18+.82*light[...,None]),.03))
        return np.array(out).reshape(len(params),-1)
    def feats(p):return np.column_stack((np.ones(len(p)),p,p*p,p[:,0]*p[:,3],p[:,1]*p[:,4]))
    X=feats(xtr);Z=feats(xte)
    (P,Pt),prior_s=tm(lambda:(prior(xtr),prior(xte)))
    W,td=tm(lambda:fit(X,y));R,tr_s=tm(lambda:fit(X,y-P))
    direct=Z@W;res=Pt+Z@R
    results["E03"]={"direct_mse":mse(direct,yt),"analytic_mse":mse(Pt,yt),"residual_mse":mse(res,yt),"direct_fit_s":td,"residual_fit_s":tr_s,"prior_train_test_s":prior_s,"same_trainable_params":int(W.size),"state_known":True}
    # E04: 9-frame translation sequences; temporal transform vs per-frame low-frequency budget.
    v=np.stack([np.stack([np.roll(im,(t//3,t-4),axis=(0,1)) for t in range(9)]) for im in te[:16]])
    C=dctn(v,axes=(1,2,3),norm="ortho")
    mask3=np.zeros((9,h,w),bool)
    for _,t,i,j in sorted((t+i+j,t,i,j) for t in range(9) for i in range(h) for j in range(w))[:189]:mask3[t,i,j]=True
    (rv,tv)=tm(lambda:idctn(C*mask3[None,:,:,:,None],axes=(1,2,3),norm="ortho"))
    cs=dctn(v,axes=(2,3),norm="ortho")
    (rs,ts2)=tm(lambda:idctn(cs*mask[None,None,:,:,None],axes=(2,3),norm="ortho"))
    results["E04"]={"clips":len(v),"frames":9,"coeff_each":int(mask3.sum()*c),"full_coeff":9*h*w*c,"spatiotemporal_mse":mse(rv,v),"spatial_mse":mse(rs,v),"spatiotemporal_inverse_s":tv,"spatial_inverse_s":ts2,"motion":"known circular translation, not human motion"}
    # E05: 5 seeded motion prediction tests, known acceleration supplied to both learned arms.
    rep=[]
    for seed in (17,23,37,51,89):
        rng=np.random.default_rng(seed);s=rng.normal(size=(512,6));p0=s[:,:2];vel=s[:,2:4];acc=s[:,4:6]*.1
        future=p0+4*vel+8*acc+.05*np.sin(vel)
        Xs=np.column_stack([np.ones(512),s]);p=p0+4*vel
        wd,t1=tm(lambda:fit(Xs[:384],future[:384]));wr,t2=tm(lambda:fit(Xs[:384],(future-p)[:384]))
        ref=future[384:];rep.append({"seed":seed,"direct":mse(Xs[384:]@wd,ref),"residual":mse(p[384:]+Xs[384:]@wr,ref),"constant_velocity":mse(p[384:],ref),"known_acceleration":mse((p+8*acc)[384:],ref),"direct_s":t1,"residual_s":t2})
    results["E05"]={"repeats":rep,"means":{k:float(np.mean([r[k] for r in rep])) for k in rep[0] if k!="seed"}}
    # E06: reuse identical immutable transformation, including key calculation.
    samples=list(te[:16])*5
    def compute(im):return dctn(im,axes=(0,1),norm="ortho")
    unc,tu=tm(lambda:[compute(im) for im in samples])
    def cache_run():
        cache={};out=[]
        for im in samples:
            key=hashlib.sha256(im.tobytes()).digest()
            if key not in cache:cache[key]=compute(im)
            out.append(cache[key])
        return out,len(cache)
    (ca,unique),tc=tm(cache_run)
    results["E06"]={"requests":len(samples),"unique":unique,"uncached_s":tu,"cached_s":tc,"max_abs_difference":float(np.max(np.abs(np.array(unc)-np.array(ca)))),"scope":"exact duplicate only"}
    # E07: train-only feature selection; add distractors to a scalar light regression.
    rng=np.random.default_rng(42);target=tr.mean((1,2,3));test_target=te.mean((1,2,3))
    Xf=np.column_stack((X,rng.normal(size=(len(X),128))));Zf=np.column_stack((Z,rng.normal(size=(len(Z),128))))
    centered=Xf-Xf.mean(0);score=np.abs(centered.T@(target-target.mean()))/np.maximum(np.sqrt((centered**2).sum(0)),1e-9)
    idx=np.argsort(score)[-12:];idx=np.unique(np.r_[0,idx])
    wf,tf=tm(lambda:fit(Xf,target,1.));ws,tss=tm(lambda:fit(Xf[:,idx],target,1.))
    results["E07"]={"full_features":Xf.shape[1],"selected_features":len(idx),"full_mse":mse(Zf@wf,test_target),"selected_mse":mse(Zf[:,idx]@ws,test_target),"full_fit_s":tf,"selected_fit_s":tss,"selection":"training-only correlation, 128 synthetic distractors"}
    # E08: same SPD ridge solution, plain vs Jacobi-preconditioned gradient, exact solve reference.
    rng=np.random.default_rng(7);A0=rng.normal(size=(256,48))*np.geomspace(.1,10,48);H=A0.T@A0+.1*np.eye(48);b=A0.T@rng.normal(size=256)
    exact,tex=tm(lambda:solve(H,b,assume_a="pos"))
    def gd(pre):
        scale=1/np.sqrt(np.diag(H)) if pre else np.ones(len(b))
        HH=scale[:,None]*H*scale[None,:];bb=scale*b
        lr=1/np.linalg.eigvalsh(HH)[-1];z=np.zeros_like(b)
        for i in range(1,2001):
            z-=lr*(HH@z-bb)
            if np.linalg.norm(H@(scale*z)-b)/np.linalg.norm(b)<1e-5:break
        return {"steps":i,"relative_residual":float(np.linalg.norm(H@(scale*z)-b)/np.linalg.norm(b)),"mse_to_exact":mse(scale*z,exact)}
    plain,tg=tm(lambda:gd(False));pre,tp=tm(lambda:gd(True))
    results["E08"]={"plain":{**plain,"seconds":tg},"preconditioned":{**pre,"seconds":tp},"exact_s":tex,"tol":1e-5,"max_steps":2000}
    # E09: actual material scene super-resolution from 24 to 48; residual linear patch features.
    def low(im):return im.reshape(len(im),24,2,24,2,3).mean((2,4))
    def up(im,order):return zoom(low(im),(1,2,2,1),order=order)
    btr=up(tr,1);bte=up(te,1);nn=up(te,0)
    def patch(im):
        return np.concatenate([np.ones(im.shape[:-1]+(1,))]+[np.roll(im,(i,j),axis=(1,2)) for i,j in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]],axis=-1).reshape(-1,16)
    f=patch(btr);g=patch(bte);target=(tr-btr).reshape(-1,3)
    W9,t9=tm(lambda:fit(f[::4],target[::4],.1));sr=bte+(g@W9).reshape(te.shape)
    results["E09"]={"nearest_mse":mse(nn,te),"bilinear_mse":mse(bte,te),"learned_residual_mse":mse(np.clip(sr,0,1),te),"fit_s":t9,"scale":2,"trainable_params":int(W9.size)}
    results["E10"]={"cinematic_noninferiority":"not tested","large_gpu_training_time":"not measured","energy_joules":"not measured","independent_human_review":"not performed","decision":"no equivalence claim; use matched proxy results to select methods"}
    report={"schema":"qaf_egi_v1","data_sha256":hashfile(a.data),"cpu":platform.processor() or platform.machine(),"platform":platform.platform(),"numpy":np.__version__,"torch":torch.__version__,"threads":torch.get_num_threads(),"train_scenes":len(tr),"test_scenes":len(te),"scope":"one CC0 textile, synthetic material spheres and derived numerical motion; not a foundation model","results":results}
    np.savez_compressed(a.out/"weights.npz",physical_residual=R,direct=W,superresolution=W9,pca=basis,mean=mu)
    report["weights_sha256"]=hashfile(a.out/"weights.npz")
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
