"""Private ELT motion diagnostics on the existing standard MP4 renderer.

Only the reported development checkpoints are supported. These are not a
validated human-video generator. No network, downloads, training or fallback
claims. Registry path is controlled by the service operator, not the project.
"""
import io,json,os
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from .core import require,sha256,local_asset,ASSETS
from .generative_research.elt_spatial_cpu import fk
from .generative_research.elt_m01_cpu import read_bvh,H
from .generative_research.elt_m01_context import predict
from PIL import ImageFont

TRACKS=("M01","M02","M03","M04","M05","M06","M07","M08","M09","M10","M11","M12")
MOTION=("M01","M02","M03","M05")
HASHES={
    "motion_weights.npz":"0d17a8d402f3aed4c70409df93221956174639b30e2300cdbd8d9c181eff8770",
    "motion_reversal.json":"1448df8b73ed3d09111fbd9d05e1ce8efe72b548f4d93b5c6ed0bcbefd64c510",
    "spatial_weights.npz":"f4014be57c9f45508605485f9fafc3c921b37e33c616511331b5064300482438",
}

def required(m):
    r=m.get("elt_required",[])
    require(isinstance(r,list) and all(isinstance(v,str) and v in TRACKS for v in r) and len(set(r))==len(r),"Invalid elt_required tracks")
    return set(r)

def status_without_motion(m):
    require(not required(m),"Requested trained ELT tracks are not connected to this renderer; use standard conceptual elt_motion preview or a validated specialist adapter")
    return {"scope":"ordinary renderer; trained ELT weights not executed",
            "tracks":{k:"not_invoked" for k in TRACKS},"model_hashes":{},"frames":0,
            "cinematic_model_trained":False}

def load_bundle(directory):
    """Verify bytes before decoding, and constrain the NPZ structures."""
    import hashlib
    root=Path(directory).resolve();data={}
    for name,expected in HASHES.items():
        p=(root/name).resolve()
        require(p.is_relative_to(root) and p.is_file() and p.stat().st_size<1_000_000,"Missing or invalid ELT artifact: "+name)
        raw=p.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==expected,"ELT artifact SHA256 mismatch: "+name)
        data[name]=raw
    def arrays(name,shapes):
        with np.load(io.BytesIO(data[name]),allow_pickle=False) as z:
            require(all(k in z.files for k in shapes),"Missing checkpoint parameter")
            out={k:z[k] for k in shapes}
        require(all(v.shape==shapes[k] and np.isfinite(v).all() for k,v in out.items()),"Invalid checkpoint shape or values")
        return out
    motion=arrays("motion_weights.npz",{"ridge9":(9,4)})
    spatial=arrays("spatial_weights.npz",{"local":(13,3),"contact_proxy":(6,1)})
    policy=json.loads(data["motion_reversal.json"])
    require(policy.get("kind")=="reversal" and len(policy["bin_alpha"])==len(policy["cuts"])+1,"Invalid motion policy")
    return motion,spatial,policy

class MotionGuide:
    def __init__(self,path,seconds,bundle):
        import re
        require(path.stat().st_size<=25_000_000,"BVH exceeds preview budget")
        require(seconds<=30,"ELT diagnostic shot must be <=30 seconds")
        motion,spatial,policy=bundle
        world,names,parents=fk(path.read_text())
        angles,anames=read_bvh(path)
        q=world-world[:,0:1];v=np.diff(q,axis=0,prepend=q[:1])
        calibration=min(30,max(4,len(q)//3));start=max(8,calibration)
        count=int(np.ceil(seconds*30))
        require(start+count+4<=min(len(q),len(angles)),"BVH too short for requested diagnostic shot")
        t=np.arange(start,start+count);j=np.arange(1,len(names));p=np.array(parents)[j]
        x=np.concatenate([v[t[:,None]-k,j] for k in range(4)]+[np.ones((len(t),len(j),1))],axis=2)
        pred=q[t].copy()
        pred[:,j]+=x@spatial["local"]
        self.current=q[t];self.forecast=pred;self.parents=parents
        av=np.diff(angles,axis=0)
        history=np.stack([av[t-1-k] for k in range(8)],axis=-1)/30.
        # Selected policy uses only temporal features; pad unused relations.
        ax=np.concatenate([history,np.ones((*history.shape[:2],1)),np.zeros((*history.shape[:2],6))],axis=-1).reshape(-1,15)
        rev=np.sum(ax[:,:7]*ax[:,1:8]<0,axis=1)>=2
        angular=predict(ax,policy)[:,None]*ax[:,0,None]*np.arange(1,H+1)
        angular[rev]=ax[rev,:9]@motion["ridge9"]
        self.angular=np.abs(angular[:,-1].reshape(len(t),-1)*30).mean(axis=1)
        self.feet=[i for i,n in enumerate(names) if re.search("foot|toe",n,re.I) and not n.endswith("_end")]
        require(bool(self.feet),"No foot/toe joints; contact model cannot execute")
        f=world[:,self.feet];speed=np.linalg.norm(np.diff(f,axis=0,prepend=f[:1]),axis=2)
        height=f[:,:,1]-float(np.quantile(f[:calibration,:,1],.05))
        proxy=(height<.01)&(speed<.003)
        cx=np.stack([height[t],speed[t],speed[t-1],speed[t-2],proxy[t].astype(float),np.ones_like(height[t])],axis=2)
        self.contact=np.clip((cx@spatial["contact_proxy"]).squeeze(-1),0,1)
        require(all(np.isfinite(z).all() for z in (self.current,self.forecast,self.angular,self.contact)),"Nonfinite ELT inference")
        self.count=count
        # Fixed orthographic projection over whole preview, not a camera model.
        self.xy=np.array([[.866,0,-.5],[0,-1,0]])
        coords=np.concatenate([self.current,self.forecast],axis=1)@self.xy.T
        self.lo=coords.min(axis=(0,1));self.hi=coords.max(axis=(0,1))
        self.frames=0

    def frame(self,t,w,h):
        i=min(self.count-1,max(0,int(t*30+1e-8)));self.frames+=1
        im=Image.new("RGB",(w,h),"#101012");d=ImageDraw.Draw(im)
        scale=min(w*.36/max(self.hi[0]-self.lo[0],1e-6),h*.37/max(self.hi[1]-self.lo[1],1e-6))
        mid=(self.lo+self.hi)/2
        def points(q,x):
            return (q@self.xy.T-mid)*scale+np.array([w*x,h*.57])
        font=ImageFont.truetype(str(ASSETS/"fonts"/"DejaVuSans.ttf"),max(10,round(min(w,h)*.025)))
        for q,cx,color,label in ((self.current[i],.27,"#F8F9FA","Observado"),(self.forecast[i],.73,"#0FBFB0","Predicho +133 ms")):
            z=points(q,cx)
            for j,p in enumerate(self.parents):
                if p>=0:d.line([tuple(z[p]),tuple(z[j])],fill=color,width=max(1,round(w/240)))
            d.text((w*cx,h*.33),label,font=font,fill=color,anchor="mt")
            if cx>.5:
                for k,j in enumerate(self.feet):
                    x,y=z[j];r=max(2,round(w*.009));p=float(self.contact[i,k])
                    d.ellipse((x-r,y-r,x+r,y+r),fill="#D4B46A" if p>=.5 else "#51616B")
        d.text((w*.5,h*.79),f"Cambio angular previsto: {self.angular[i]:.2f} deg | contacto: proxy",font=font,fill="white",anchor="mt")
        return im

class Runtime:
    def __init__(self,m,base):
        self.guides={};self.hashes={};self.ordinary=None
        requested=required(m)
        shots=[s for s in m.get("shots",[]) if s.get("kind")=="elt_motion"]
        if not shots:
            self.ordinary=status_without_motion(m);return
        require(m.get("mode")=="conceptual","ELT motion is conceptual diagnostic only")
        require(requested<=set(MOTION),"Requested ELT specialist has no runtime adapter")
        directory=os.environ.get("QAF_ELT_MODEL_DIR")
        require(directory,"Configure QAF_ELT_MODEL_DIR with verified private checkpoints")
        bundle=load_bundle(directory);self.hashes=dict(HASHES)
        for s in shots:
            path=local_asset(base,s["asset"])
            self.guides[id(s)]=MotionGuide(path,s["end"]-s["start"],bundle)

    def frame(self,shot,t,w,h):
        return self.guides[id(shot)].frame(t,w,h)

    def report(self):
        if self.ordinary is not None:return self.ordinary
        n=sum(g.frames for g in self.guides.values())
        return {"scope":"ELT diagnostic motion preview, not photorealistic generation",
                "tracks":{k:("executed_development_proxy" if k in MOTION and n else "not_invoked") for k in TRACKS},
                "model_hashes":self.hashes,"frames":n,"cinematic_model_trained":False,
                "contact_is_geometric_proxy":True,"actor_rights_and_generalization_certified":False,
                "phase_controller_used":False}
