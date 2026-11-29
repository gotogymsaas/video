"""C10: end-to-end CPU research fixture and guarded real-pair preparation.

The fixture emits a synthetic animation and a report, NOT a generated human
video or a production release. Real LTX execution remains an external step.
"""
import argparse, hashlib, json, os, shutil, subprocess, tempfile, time
from pathlib import Path
import numpy as np
from . import components as c
from . import tensor

def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):h.update(block)
    return h.hexdigest()

def write_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode="w",encoding="utf-8",delete=False) as f:
        tmp=Path(f.name)
        try:json.dump(data,f,indent=2,allow_nan=False);f.write("\n")
        except Exception:tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def fixture(seed=22,backend="tensor"):
    rng=np.random.default_rng(seed);start=time.perf_counter();stages={}
    k=24;lo=9;hi=15;h=rng.normal(0,.15,k)
    a=rng.uniform(-.5,.5,k-1);b=rng.uniform(-.5,.5,k-1)
    a[[lo-1,hi-1]]=b[[lo-1,hi-1]]=0
    # Distinct editorial utility offsets; illustrative, not learned.
    base=np.array([.9,.8,.7,.1,.0,-.1]);w=np.full(5,.1)
    d=tensor.decide(h,a,b,lo,hi,base,w,budget=3,t=.4,max_sites=6,backend=backend)
    stages["C01"]=d
    # Fixed synthetic temporal covariance. The chosen observations inform the
    # region of correction, rather than being independent demo outputs.
    n=32;t=np.linspace(0,1,n);P=np.exp(-abs(t[:,None]-t[None,:])*8)
    g=np.exp(-((t-.55)/.15)**2);g/=g.sum()
    o=c.observe(P,np.eye(n),np.full(n,.05),g,np.ones(n),8)
    stages["C02"]={key:v for key,v in o.items() if key!="posterior"}
    pos=np.zeros((n,3,2));pos[:,0]=[.45,.35]
    pos[:,1]=np.c_[.45+.16*np.sin(2*np.pi*t),.60+0*t]
    pos[:,2]=[.45,.85]
    truth=pos.copy();pos[12:19,1]+=rng.normal(0,.025,(7,2))
    observed=np.zeros((n,3),bool);observed[o["selected"]]=True
    # Fixture starts from finite noisy estimates. No claim that unobserved values are measured.
    left=max(0,min(o["selected"])-2);right=min(n,max(o["selected"])+3)
    edges=[[0,1],[1,2]];lengths=np.array([.25,.25]);contact=np.ones(n,bool)
    before=c.motion_metrics(pos,24,edges,lengths,contact,2)
    corrected,m=c.correct_motion(pos,observed,edges,lengths,contact,2,left,right)
    after=c.motion_metrics(corrected,24,edges,lengths,contact,2)
    stages["C03"]={**m,"before":before,"after":after,
        "fixture_rmse_before":float(np.sqrt(np.mean((pos-truth)**2))),
        "fixture_rmse_after":float(np.sqrt(np.mean((corrected-truth)**2))),
        "units":"normalized fixture coordinates"}
    # Linear spring-chain tangent driven by corrected motion.
    A=np.diag(np.full(12,3.))+np.diag(np.full(11,-1.),1)+np.diag(np.full(11,-1.),-1)
    rhs=np.linspace(0,1,12)*float(np.max(abs(corrected-pos)))
    displacement,m=c.cloth_step(A,rhs,list(range(1,11)),[0,11])
    stages["C04"]={**m,"global_difference":float(np.linalg.norm(displacement-np.linalg.solve(A,rhs)))}
    anchors=np.array([[0.,0.],[1.,0.],[0.,1.]])
    R,t0,error=c.align_anchors(anchors,anchors@np.array([[0.,-1.],[1.,0.]])+[2.,3.])
    train=rng.normal(size=(64,2))@rng.normal(size=(2,8))
    mean,U,mem=c.memory_basis(train)
    z,cov=c.reduced_update(np.zeros(U.shape[1]),np.eye(U.shape[1]),np.eye(U.shape[1]),
        np.eye(U.shape[1])*.01,U,np.eye(8)*.1,train[-1]-mean)
    stages["C05"]={**mem,"anchor_rmse":error,"state_size":len(z),"covariance_trace":float(np.trace(cov))}
    # C06 synthetic controls only. Real data require build_manifest and rights review.
    controls=[dict(id="synthetic-pose",kind="pose",verified_pair=True,rights_review_record="fixture-not-human-data",
                   synthetic=True,cost=2.,risk=.1,predicted_loss=.2,cost_weight=.01),
              dict(id="synthetic-depth",kind="depth",verified_pair=True,rights_review_record="fixture-not-human-data",
                   synthetic=True,cost=3.,risk=.2,predicted_loss=.3,cost_weight=.01)]
    stages["C06"]=c.select_control(controls,3.,.3,synthetic=True)
    stages["C07"]=c.allocate_ranks([[(1,8,.5),(2,16,.15)],[(1,8,.4),(2,16,.1)]],24)
    # Feed QUBO selected shots to chain plan. The classic DP is a separate baseline.
    choice=np.array(d["action"] if d["action"] is not None else [0]*6)
    unary=np.c_[np.ones(6)*.4,.6-.5*choice]
    pair=np.zeros((5,2,2));pair[:,1,1]=.2
    plan=c.plan_chain(unary,pair,3,np.tile([0,1],(6,1)))
    samples=c.allocate_samples([1.,4.,9.],[1.,1.,1.],[1.,1.,1.],24)
    stages["C08"]={"plan":plan,"sampling":samples,"renderer_adaptive_sampling_integrated":False}
    # Select closure of a defect in a known local fixture graph.
    parent={i:([i-1] if i>0 else []) for i in range(n)}
    closure=c.ancestors([right-1],parent,n)
    alpha=np.zeros((n,48,64,1));alpha[left:right,12:36,16:48]=1
    original=np.zeros((n,48,64,3));candidate=original.copy();candidate[...,1]=.6
    _,roi=c.compose_roi(original,candidate,alpha)
    stages["C09"]={**roi,"closure_nodes":len(closure),"global_attention_certificate":False}
    decision=c.decide_intervals([.8,.4],[.9,.6],[True,True],bounds_verified=True)
    stages["C10"]={"fixture_interval_decision":decision,
        "status":"review" if d["action"] is not None else "abstain",
        "production_approved":False,"training_executed":False}
    report={"schema":"qaf_cinema_bif_fixture_v1","seed":seed,"backend":backend,
        "status":"synthetic_pipeline_executed","stages":stages,
        "human_motion_validated":False,"qaf_superiority_claim":False,
        "wall_seconds":time.perf_counter()-start}
    report["fixture_render_parameters"]={"cloth_offset":float(displacement[6]),"camera_plan":plan["path"],"repair_region":[left,right],"memory_rank":mem["rank"]}
    return report,corrected

def export_fixture(path,pose,report):
    """Encode a small synthetic motion illustration using FFmpeg, with probe/decode."""
    from PIL import Image,ImageDraw
    path=Path(path);path.mkdir(parents=True,exist_ok=True)
    if (path/"fixture.mp4").exists():raise ValueError("refuse to overwrite fixture")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and FFprobe required for MP4")
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        root=Path(tmp)
        for i,q in enumerate(pose):
            im=Image.new("RGB",(320,240),(20,27,39));draw=ImageDraw.Draw(im)
            params=report["fixture_render_parameters"]
            shot=min(5,i*6//len(pose)); zoom=1+.05*params["camera_plan"][shot]
            pts=[(int((x-.5)*220*zoom+160),int((y-.5)*185*zoom+120)) for x,y in q]
            # Synthetic cloth ribbon, driven by the Schur displacement.
            x,y=pts[1];offset=int(params["cloth_offset"]*150)
            draw.polygon([(x-18,y-12),(x+18,y-12),(x+24+offset,y+28),(x-24+offset,y+28)],fill=(52,105,145))
            draw.line(pts,fill=(80,200,230),width=5)
            for x,y in pts:draw.ellipse((x-5,y-5,x+5,y+5),fill=(240,240,240))
            draw.text((12,10),"QAF BIF | SYNTHETIC FIXTURE",fill=(255,255,255))
            draw.text((12,222),f"frame {i+1}/{len(pose)} - not human footage",fill=(255,255,255))
            # Local deterministic correction of a simulated overlay defect.
            before=np.asarray(im,dtype=float)/255
            if params["repair_region"][0]<=i<params["repair_region"][1]:
                damaged=before.copy(); damaged[30:45,270:290]=[1.,0.,0.]
                mask=np.zeros(before.shape[:-1]+(1,));mask[30:45,270:290]=1
                repaired,check=c.compose_roi(damaged,before,mask)
                if check["outside_max_change"]!=0:raise ArithmeticError("repair outside mask")
                im=Image.fromarray(np.rint(repaired*255).astype(np.uint8))
            im.save(root/f"{i:04d}.png")
        dest=root/"fixture.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-framerate","24","-i",str(root/"%04d.png"),
            "-c:v","libx264","-pix_fmt","yuv420p","-threads","1",str(dest)],check=True,timeout=60)
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(dest),"-f","null","-"],check=True,timeout=60)
        data=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0",
            "-show_entries","stream=nb_read_frames,width,height,codec_name,avg_frame_rate","-of","json",str(dest)],timeout=30))
        s=data["streams"][0]
        if int(s["nb_read_frames"])!=len(pose) or s["codec_name"]!="h264" or s["avg_frame_rate"]!="24/1":
            raise RuntimeError("fixture encode verification failed")
        os.replace(dest,path/"fixture.mp4")
    report["fixture_video"]={**s,"sha256":digest(path/"fixture.mp4"),"decoded":True}
    write_json(path/"report.json",report)
    return report

def prepare_pairs(spec,private_root,review,output):
    """Run the existing LTX byte/frame gate then match a PRIVATE human review.
    This is preflight, not legal validation or a GPU execution.
    """
    from scripts.qaf_cinema_ltx_control_adapter import build_manifest
    root=Path(private_root).resolve();out=Path(output).resolve()
    if not out.is_relative_to(root):raise ValueError("output must be in private workspace")
    if any(not Path(f).resolve().is_relative_to(root) for f in (spec,review)):
        raise ValueError("pair spec and review must stay in private workspace")
    if any((parent/".git").exists() for parent in (root,*root.parents)):
        raise ValueError("private workspace must be outside Git worktree")
    if out.exists():raise ValueError("refuse to overwrite preflight output")
    data=build_manifest(spec,root)
    approved=json.loads(Path(review).read_text(encoding="utf-8"))
    if approved.get("schema")!="qaf_cinema_bif_pair_review_v1":raise ValueError("invalid review")
    rows=approved.get("pairs",[])
    for m in data["samples"]:
        matches=[r for r in rows if r.get("target_sha256")==m["target_sha256"] and
                 r.get("reference_sha256")==m["reference_sha256"]]
        if len(matches)!=1:raise ValueError("missing or ambiguous pair review")
        r=matches[0]
        if (r.get("approved") is not True or r.get("no_minors") is not True
            or not all(isinstance(r.get(key),str) and r[key].strip() for key in
                ("rights_record","consent_record","reviewer","review_date","split_group"))
            or r.get("split") not in ("train","validation","test")):
            raise ValueError("human review incomplete")
        if (m["frame_count"]-1)%8:raise ValueError("invalid LTX temporal bucket")
    groups={}
    for r in rows:
        if not r.get("split_group") or r.get("split") not in ("train","validation","test"):
            raise ValueError("invalid split review")
        groups.setdefault(r["split_group"],set()).add(r["split"])
    if any(len(s)!=1 for s in groups.values()):raise ValueError("split group leakage")
    result={"schema":"qaf_cinema_bif_preflight_v1","status":"technical_preflight_only",
        "paired_samples":len(data["samples"]),"manifest":data,
        "training_executed":False,"quota_verified":False,"legal_certification":False}
    write_json(out,result);return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    d=sub.add_parser("demo");d.add_argument("--out",type=Path,required=True);d.add_argument("--seed",type=int,default=22)
    d.add_argument("--backend",choices=["auto","tensor","exact"],default="tensor");d.add_argument("--mp4",action="store_true")
    d=sub.add_parser("prepare-pairs");d.add_argument("--spec",type=Path,required=True)
    d.add_argument("--private-root",type=Path,required=True);d.add_argument("--review",type=Path,required=True);d.add_argument("--out",type=Path,required=True)
    e=sub.add_parser("preview-project");e.add_argument("project",type=Path);e.add_argument("--spec",type=Path,required=True);e.add_argument("--out",type=Path,required=True);e.add_argument("--profile",choices=["proxy","vertical","landscape-proxy","horizontal"],default="proxy")
    e=sub.add_parser("presentation-preview");e.add_argument("project",type=Path);e.add_argument("--out",type=Path,required=True);e.add_argument("--preset",choices=["run_club","coastal_pulse","future_stride"],default="run_club");e.add_argument("--profile",choices=["proxy","vertical","landscape-proxy","horizontal"],default="proxy");e.add_argument("--seed",type=int,default=22);e.add_argument("--script",type=Path,help="Optional separate voice audition, never auto-attached")
    e=sub.add_parser("communication-preview");e.add_argument("project",type=Path);e.add_argument("--spec",type=Path,required=True);e.add_argument("--out",type=Path,required=True);e.add_argument("--preset",choices=["run_club","coastal_pulse","future_stride"],default="run_club");e.add_argument("--profile",choices=["proxy","vertical","landscape-proxy","horizontal"],default="proxy");e.add_argument("--seed",type=int,default=22)
    a=p.parse_args(argv)
    if a.command=="demo":
        if (a.out/"report.json").exists():p.error("refuse to overwrite report")
        report,pose=fixture(a.seed,a.backend)
        if a.mp4:export_fixture(a.out,pose,report)
        else:write_json(a.out/"report.json",report)
        print(json.dumps({"status":report["status"],"stages":len(report["stages"]),
             "decision":report["stages"]["C01"]["status"],"report":str(a.out/"report.json")}))
    elif a.command=="preview-project":
        from .editorial import preview
        r=preview(a.project,a.spec,a.out,a.profile)
        print(json.dumps({"status":"preview_pending_review","plan":r["plan"],"output":str(a.out)}))
    elif a.command=="presentation-preview":
        from ..presentation_adaptive import preview_presentation
        r=preview_presentation(a.project,a.out,a.preset,a.profile,a.seed,a.script)
        print(json.dumps({"status":"preview_pending_review","report":str(a.out/"presentation-report.json"),"music":r["music"]["preset"]}))
    elif a.command=="communication-preview":
        from ..communication_pipeline import preview
        r=preview(a.project,a.spec,a.out,a.preset,a.profile,a.seed)
        print(json.dumps({"status":"preview_pending_review","output":str(a.out/"preview.mp4")}))
    else:
        r=prepare_pairs(a.spec,a.private_root,a.review,a.out)
        print(json.dumps({"status":r["status"],"pairs":r["paired_samples"]}))
    return 0
