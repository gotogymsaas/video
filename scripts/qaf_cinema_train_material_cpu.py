#!/usr/bin/env python3
"""CPU supervised lighting and depth pilot using a real CC0 PBR color texture.

Original synthetic Lambertian spheres are not people, cities or a foundation image generator.
Train/test use separate texture regions and independent scenes; not independent materials.
"""
from __future__ import annotations
import argparse,hashlib,io,json,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_texture(path):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if ("color" in n.lower() or "albedo" in n.lower()) and n.lower().endswith((".jpg",".png"))]
        if len(names)!=1:raise ValueError("Expected one original color map: "+str(names))
        raw=z.read(names[0])
    with Image.open(io.BytesIO(raw)) as im:tex=np.asarray(im.convert("RGB").resize((256,256)),np.float64)/255
    return tex,names[0],hashlib.sha256(raw).hexdigest()
def corpus(tex,n,seed,split):
    rng=np.random.default_rng(seed);y,x=np.mgrid[-1:1:48j,-1:1:48j]
    imgs=[];depths=[];masks=[];params=[]
    for _ in range(n):
        cx,cy=rng.uniform(-.15,.15,2);r=rng.uniform(.55,.85)
        nx=(x-cx)/r;ny=(y-cy)/r;inside=nx*nx+ny*ny<=1
        nz=np.sqrt(np.maximum(0,1-nx*nx-ny*ny))
        az=rng.uniform(-np.pi,np.pi);elev=rng.uniform(.35,1.3)
        light=np.array([np.cos(az)*np.cos(elev),np.sin(az)*np.cos(elev),np.sin(elev)])
        diffuse=np.maximum(0,nx*light[0]+ny*light[1]+nz*light[2])
        # Nonoverlapping original texture regions, not random frame leakage.
        offset=0 if split=="train" else 128
        sx=int(rng.integers(offset,offset+81));sy=int(rng.integers(0,209))
        patch=tex[sy:sy+48,sx:sx+48]
        rgb=np.where(inside[...,None],patch*(.18+.82*diffuse[...,None]),.03)
        depth=np.where(inside,nz,0)
        imgs.append(rgb);depths.append(depth);masks.append(inside);params.append([cx,cy,r,*light])
    return np.array(imgs),np.array(depths),np.array(masks),np.array(params)
def light_features(images,masks):
    y,x=np.mgrid[-1:1:48j,-1:1:48j];rows=[]
    for im,m in zip(images,masks):
        v=im.mean(-1)*m;total=max(v.sum(),1e-9)
        rows.append([1,v.sum()/max(m.sum(),1),np.sum(v*x)/total,np.sum(v*y)/total,
                     np.sum(v*x*x)/total,np.sum(v*y*y)/total,np.sum(v*x*y)/total])
    return np.asarray(rows)
def depth_features(images,masks):
    y,x=np.mgrid[-1:1:48j,-1:1:48j];rows=[]
    for im,m in zip(images,masks):
        # Known silhouette centering is part of the feature contract.
        cx=x[m].mean();cy=y[m].mean()
        dx=x-cx;dy=y-cy
        r=max(np.sqrt(m.sum()/np.pi)*2/47,1e-6)
        rho2=(dx*dx+dy*dy)/(r*r)
        lum=im.mean(-1)
        rows.append(np.stack([np.ones_like(x),rho2,rho2**2,rho2**3,lum,dx,dy],-1))
    return np.asarray(rows)
def ridge(x,y,alpha=.01):
    return np.linalg.solve(x.T@x+alpha*np.eye(x.shape[1]),x.T@y)
def mse(a,b):return float(np.mean((a-b)**2))
def main():
    p=argparse.ArgumentParser();p.add_argument("--texture",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);tex,member,memberhash=load_texture(a.texture)
    tr=corpus(tex,192,1701,"train");te=corpus(tex,64,8902,"test")
    ltr=light_features(tr[0],tr[2]);lte=light_features(te[0],te[2])
    lw=ridge(ltr,tr[3][:,3:]);lp=lte@lw
    dx=depth_features(tr[0],tr[2]);tx=depth_features(te[0],te[2])
    dw=ridge(dx[tr[2]],tr[1][tr[2]],.1);dp=np.clip(tx[te[2]]@dw,0,1)
    # Known ideal sphere geometry remains the strong analytic baseline.
    geom=np.sqrt(np.maximum(0,1-tx[te[2]][:,1]))
    report={"schema":"qaf_cpu_visual_material_pilot_v1","scope":"synthetic spheres with real CC0 textile color map; not text-to-image or human realism",
      "source":{"archive_sha256":h(a.texture),"member":member,"member_sha256":memberhash,"license":"CC0","url":"https://ambientcg.com/view?id=Fabric081A"},
      "train_scenes":192,"test_scenes":64,"split":"disjoint scene seeds and left/right source texture regions; one material only",
      "light_direction":{"learned_mse":mse(lp,te[3][:,3:]),"mean_baseline_mse":mse(tr[3][:,3:].mean(0),te[3][:,3:])},
      "depth_foreground":{"learned_mse":mse(dp,te[1][te[2]]),"mean_baseline_mse":mse(tr[1][tr[2]].mean(),te[1][te[2]]),"silhouette_analytic_baseline_mse":mse(geom,te[1][te[2]])},
      "trained":True,"commercial_quality_validated":False,"actual_foundation_training":False}
    np.savez_compressed(a.out/"training_pairs.npz",train_rgb=tr[0].astype(np.float32),train_depth=tr[1].astype(np.float32),train_mask=tr[2],train_params=tr[3],test_rgb=te[0].astype(np.float32),test_depth=te[1].astype(np.float32),test_mask=te[2],test_params=te[3])
    np.savez_compressed(a.out/"weights.npz",light=lw,depth=dw)
    report["dataset_sha256"]=h(a.out/"training_pairs.npz");report["weights_sha256"]=h(a.out/"weights.npz")
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
