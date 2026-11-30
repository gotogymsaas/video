"""C11-C20 media integration. Private preview, not automatic publication.
CPU symbolic music, authorized recorded candidates, measured voice guides,
scientific data assets and existing cinema renderer. No neural training.
"""
from __future__ import annotations
import copy, json, math, os, shutil, tempfile
from pathlib import Path
import numpy as np
from . import communication_research as c
from .core import atomic_json, local_asset, sha256, require
from .voice_lab import decode
from .presentation_adaptive import voice_report

def make_score(project,preset,cues,voice):
    from .music_research.synthesis import PRESETS
    cfg=PRESETS[preset];seconds=project["duration"];beat=60/cfg["bpm"]
    bounds=[0.,*cues,seconds];sr=16000
    voice=np.asarray(voice,float)
    rms=max(float(np.sqrt(np.mean(voice**2))),1e-8)
    activity=[];density=[]
    for lo,hi in zip(bounds,bounds[1:]):
        x=voice[round(lo*sr):round(hi*sr)]
        activity.append(float(min(1,np.sqrt(np.mean(x*x))/rms)) if len(x) else 0.)
        density.append(min(1.,sum(lo<=s["start"]<hi for s in project["shots"])/3))
    targets=np.array([.42,.62,.90,.55]);act=np.array(activity);den=np.array(density)
    # C11 joint plan: choose energy and motif density together, with visual-load proxy.
    modes=np.array([[.3,.4],[.5,.6],[.75,.8],[1.,1.]])
    U=(targets[:,None]-modes[:,0])**2+.25*act[:,None]*modes[:,0]**2+.15*den[:,None]*modes[:,1]**2
    J=np.broadcast_to(.05*np.sum(abs(modes[:,None,:]-modes[None,:,:]),axis=-1),(3,4,4))
    joint=c.plan_joint(U,J,np.ones_like(U,bool))
    desired=modes[joint["path"],0]
    energy=c.energy_plan(desired,act,levels=[.25,.5,.75,1.])
    bars=len(np.arange(0,seconds,beat*4));roots=[0,5,3,7];V=[];loss=[]
    for bar in range(bars):
        root=cfg["root"]+roots[(bar//2)%4]
        V.append([[root+12,root+15,root+19],[root+15,root+19,root+24],
                  [root+7,root+12,root+15]])
        loss.append([0.,.03,.06])
    harmony=c.voice_leading(V,loss)
    if harmony["status"]!="planned":raise ValueError("no feasible original harmony")
    # Original symbolic motif catalog, not a trained brand model. PCA of catalog
    # descriptors is used to select near the declared reference in reduced space.
    catalog=np.array([[12,19,22,15],[12,19,24,15],[12,17,22,15],
                      [12,15,19,15],[12,19,22,17],[12,17,19,15]],int)
    descriptors=np.diff(catalog,axis=1).astype(float)
    memory=c.motif_memory(descriptors,.01)
    basis=np.asarray(memory["basis"]);mean=np.asarray(memory["mean"])
    projected=(descriptors-mean)@basis
    ref=projected[0];dense=float(np.mean(modes[joint["path"],1]))
    # Choose a variant near the anchor, favoring smaller steps at high density.
    costs=np.sum((projected-ref)**2,axis=1)/100+.02*dense*np.abs(descriptors).sum(axis=1)
    chosen=int(np.argmin(costs))
    signature=c.motif_signature(catalog[chosen],[.75,.75,1.25,.75])
    score={"levels":energy["levels"],"voicings":harmony["voicings"],"motif":catalog[chosen].tolist()}
    return score,{"C11":joint,"C12":harmony,"C13":{"catalog_size":len(catalog),"memory":memory,
        "selected":chosen,"signature":signature},"C14":energy,"activity_proxy":activity,
        "visual_density_proxy":density,"score":score,"scope":"original DSP; hand-authored costs"}

def measure_prosody(x,sr=16000):
    """Conservative autocorrelation F0 proxy; missing unvoiced frames stay missing."""
    x=np.asarray(x,float);size=round(.04*sr);hop=round(.04*sr)
    f0=[];energy=[];times=[]
    for i in range(0,len(x)-size+1,hop):
        w=x[i:i+size];rms=float(np.sqrt(np.mean(w*w)));energy.append(rms);times.append((i+size/2)/sr)
        w=w-w.mean();den=float(w@w)
        if rms<.008 or den<1e-9:f0.append(np.nan);continue
        ac=np.correlate(w,w,"full")[size-1:]
        lo=max(1,round(sr/400));hi=min(size-2,round(sr/75))
        j=lo+int(np.argmax(ac[lo:hi+1]))
        f0.append(sr/j if ac[j]/den>=.55 else np.nan)
    f0=np.asarray(f0)
    # Chunk only for the bounded dense research smoother; preserve missing frames.
    guided=np.concatenate([c.smooth_prosody(f0[i:i+512],np.isfinite(f0[i:i+512]),2.)
                            for i in range(0,len(f0),512)]) if len(f0) else f0
    return {"times":times,"rms":energy,"f0_hz":[float(v) if np.isfinite(v) else None for v in f0],
            "guide_hz":[float(v) if np.isfinite(v) else None for v in guided],
            "scope":"autocorrelation estimate; guide not a pitch edit"}

def choose_voice(project,root,spec):
    """C15/C16: choose a complete pre-reviewed take, never splice speech or
    claim ASR verification. All alternatives must bind the exact same text.
    """
    original=project["voice"];caption_text=[x["text"] for x in project.get("subtitles",[])]
    rows=spec.get("voice_candidates",[])
    if not rows:
        path=local_asset(root,original);x=decode(path,16000)
        if len(x)/16000>project["duration"]+.02:raise ValueError("voice exceeds episode")
        return {"C15":measure_prosody(x),"C16":{"status":"original_retained","candidate_count":1,
                "neural_synthesis":False}}
    if not caption_text or not 1<=len(rows)<=16:raise ValueError("reviewed captions and bounded candidates required")
    metrics=[];features=[];valid=[];guides=[];seen=set()
    for row in rows:
        name=row["asset"]
        if name in seen:raise ValueError("duplicate voice candidate")
        seen.add(name)
        path=local_asset(root,name)
        record=project["assets"].get(name,{})
        if path.suffix.lower()!=".wav" or record.get("sha256")!=sha256(path) or row.get("sha256")!=sha256(path):
            raise ValueError("voice candidate hash mismatch")
        caps=row.get("subtitles",[]);last=0.
        for cue in caps:
            if not last<=cue["start"]<cue["end"]<=project["duration"]:raise ValueError("invalid candidate captions")
            last=cue["end"]
        x=decode(path,16000);guide=measure_prosody(x);guides.append(guide)
        # Supplied human/ASR review metrics, not inferred truth from signal.
        q=np.asarray(row["metrics"],float)
        if q.shape!=(3,) or not np.isfinite(q).all() or (q<0).any() or (q>1).any():
            raise ValueError("expected normalized reviewed WER, prosody loss, identity loss")
        approved=(row.get("reviewed") is True and bool(row.get("consent_record")) and bool(row.get("reviewer"))
                  and [z["text"] for z in caps]==caption_text and len(x)/16000<=project["duration"]+.02
                  and row.get("text_verified") is True)
        metrics.append(q.tolist());features.append([float(np.sqrt(np.mean(x*x))),len(x)/16000/project["duration"]])
        valid.append(approved)
    # Whole-take choice avoids artificial joins. No eligible candidate -> fail closed.
    result=c.voice_candidates([metrics],[features],[valid],[2,1,1])
    if result["status"]!="planned":raise ValueError("no eligible authorized reviewed voice take")
    idx=result["path"][0];row=rows[idx]
    project["voice"]=row["asset"];project["subtitles"]=copy.deepcopy(row["subtitles"])
    project["caption_audio_sha256"]=row["sha256"]
    project.setdefault("reviews",{})["voice"]={"approved":False,"reviewer":"","at":""}
    return {"C15":guides[idx],"C16":{**result,"selected_asset":row["asset"],"candidate_count":len(rows),
                                  "neural_synthesis":False,"scope":"whole authorized recorded take"}}

def _register(project,root,path,origin,rights):
    name=path.relative_to(root).as_posix()
    project.setdefault("assets",{})[name]={"sha256":sha256(path),"origin":origin,"rights":rights,"privacy":"private"}
    return name

def graph_asset(project,root,entry,index,profile):
    """C17-C19: use actual registered data, preserve mandatory evidence,
    render an opaque, legible card at target resolution. Full series remains.
    """
    from PIL import Image, ImageDraw, ImageFont
    from .core import PROFILES
    s=project["shots"][index];name=entry["data_asset"];path=local_asset(root,name)
    if project["assets"].get(name,{}).get("sha256")!=sha256(path):
        raise ValueError("unregistered scientific data")
    data=json.loads(path.read_text(encoding="utf8"))
    if set(data)!={"x","y","x_label","y_label","source","title","scope","mandatory"}:
        raise ValueError("single continuous series schema required; bands require separate renderer")
    if any(not isinstance(data[k],str) or not data[k].strip() for k in ("x_label","y_label","source","title","scope")):
        raise ValueError("graph evidence metadata required")
    if not s.get("claim_ids"):raise ValueError("graph shot must bind claim")
    claims=[project["claims"][k] for k in s["claim_ids"]]
    if not all(claim.get("evidence_asset")==name for claim in claims):
        raise ValueError("all graph shot claims must bind the same data evidence")
    if s.get("title","")!=data["title"] or s.get("body","") not in ("",data["scope"]) or s.get("eyebrow",""):
        raise ValueError("dedicated graph shot must preserve title/scope and contain no extra copy")
    nodes=[dict(id=k,utility=1,cost=1,requires=[]) for k in ("title","axes","source","scope","series")]
    nodes.extend(entry.get("optional_nodes",[]))
    if any(n["id"] not in ("minmax","grid") for n in nodes[5:]):raise ValueError("unknown optional graph node")
    selected=c.select_visual(nodes,entry.get("visual_budget",7),["title","axes","source","scope","series"])
    if selected["status"]!="planned":raise ValueError("mandatory evidence exceeds budget")
    t=np.asarray(data["x"],float);y=np.asarray(data["y"],float)
    if len(t)>20000:raise ValueError("graph point budget exceeded")
    motion=entry.get("motion")
    mandatory=list(data["mandatory"])
    if motion is not None:
        if not isinstance(motion,dict) or not isinstance(motion.get("events",[]),list):
            raise ValueError("invalid chart motion specification")
        if len(motion.get("events",[]))>8:raise ValueError("too many accents")
        mandatory.extend(e["sample_index"] for e in motion.get("events",[]))
    graph=c.simplify_series(t,y,float(entry.get("epsilon",0.)),mandatory)
    ix=graph["indices"];w,h=PROFILES[profile];vertical=profile in ("proxy","vertical")
    # Full card in safe region, captions have reserved lower band.
    cw,ch=round(w*.84),round(h*.66);scale=w/1080 if vertical else h/1080
    im=Image.new("RGB",(cw,ch),"#101012");d=ImageDraw.Draw(im)
    fontpath=local_asset(root,project["fonts"]["regular"])
    def font(n):return ImageFont.truetype(str(fontpath),max(1,n))
    def txt(text,x,y,width,height,preferred=36,min_size=26,max_lines=2,duration=None):
        pref=max(12,round(preferred*scale));minimum=max(10,round(min_size*scale))
        z=c.typography_choice(text,lambda a,n:d.textlength(a,font=font(n)),width,height,
             duration if duration is not None else s["end"]-s["start"],pref,minimum,
             "#F8F9FA","#101012",max_lines=max_lines)
        if z["status"]!="planned":raise ValueError("scientific graphic text needs editorial review: "+text)
        f=font(z["font_size"]);step=z["font_size"]*1.25
        for j,line in enumerate(z["lines"]):
            pos=(x,round(y+j*step));box=d.textbbox(pos,line,font=f)
            if box[0]<0 or box[1]<0 or box[2]>x+width or box[3]>y+height:raise ValueError("graph text overflow")
            d.text(pos,line,font=f,fill="#F8F9FA")
        return z
    pad=round(cw*.055);wide=cw-2*pad
    reports=[txt(data["title"],pad,round(ch*.025),wide,ch*.14,42,28,2)]
    reports.append(txt(data["y_label"],pad,round(ch*.17),wide,ch*.08,28,22,1))
    L,R=round(cw*.20),round(cw*.94);T,B=round(ch*.28),round(ch*.65)
    ymin,ymax=float(y.min()),float(y.max());ymin=min(ymin,ymax-1e-9);dy=ymax-ymin
    def xy(i):return (L+(t[i]-t[0])/(t[-1]-t[0])*(R-L),B-(y[i]-ymin)/dy*(B-T))
    d.line([(L,T),(L,B),(R,B)],fill="#A6A9AB",width=max(1,round(scale*2)))
    for j in range(3):
        yy=B-(B-T)*j/2;label=f"{ymin+dy*j/2:.4g}"
        f=font(max(10,round(24*scale)))
        if d.textlength(label,font=f)>L-pad:raise ValueError("axis label overflow")
        d.text((pad,yy),label,font=f,fill="#E0E3E6",anchor="lm")
        if "grid" in selected["selected"]:d.line([(L,yy),(R,yy)],fill="#34434A")
    d.line([xy(i) for i in ix],fill="#0FBFB0",width=max(2,round(scale*4)))
    f=font(max(10,round(24*scale)))
    d.text((L,B+4),f"{t[0]:.4g}",font=f,fill="#E0E3E6")
    d.text((R,B+4),f"{t[-1]:.4g}",font=f,fill="#E0E3E6",anchor="rt")
    reports.append(txt(data["x_label"],pad,round(ch*.72),wide,ch*.08,28,22,1))
    # Source, scope and numeric compression tolerance are always visible.
    status="/".join(sorted({claim["status"] for claim in claims}))
    meta=f'{data["source"]} | {data["scope"]} | {status} | err <= {float(entry.get("epsilon",0.)):.3g}'
    if sum(len(z) for z in (data["title"],data["x_label"],data["y_label"],meta))/(s["end"]-s["start"])>20:
        raise ValueError("scientific graphic reading budget exceeded")
    reports.append(txt(meta,pad,round(ch*.80),wide,ch*.18,26,20,3))
    if "minmax" in selected["selected"]:
        for i in {int(np.argmin(y)),int(np.argmax(y))}:
            x,yy=xy(i);d.ellipse((x-3,yy-3,x+3,yy+3),fill="#D4B46A")
    dest=root/"assets"/f"communication-graph-{index}.png"
    if dest.exists():raise ValueError("reserved graph path")
    dest.parent.mkdir(parents=True,exist_ok=True);im.save(dest)
    s["communication_graph"]=_register(project,root,dest,"Derived scientific chart from "+name,
                                        project["assets"][name]["rights"])
    # Preserve existing claim and data, replace only visual representation on
    # explicitly authorized chart shot. Existing copy remains in manifest.
    motion_report=None
    if motion is not None:
        from .motion_graphics import chart_plan
        points={i:[xy(i)[0]/cw,xy(i)[1]/ch] for i in ix}
        frames=round((s["end"]-s["start"])*project["fps"])
        motion_report=chart_plan(motion.get("events",[]),frames,points,
                                 gap=motion.get("gap",0),reduced_motion=motion.get("reduced_motion",False))
        if motion_report["status"]=="abstain":raise ValueError(motion_report["reason"])
        s["communication_motion"]=motion_report
    return {"C17":selected,"C18":{**graph,"data_sha256":sha256(path)},"C19":reports,"C21":motion_report,
            "asset":s["communication_graph"],"profile":profile}

def preview(project,specification,output,preset="run_club",profile="proxy",seed=22,*,treatment="adaptive"):
    """Full private review package; atomic destination after technical checks."""
    from .cinema_project import load_cinema,validate_cinema
    from .cinema_pipeline import render_cinema
    from .music_production import produce_music
    if treatment not in ("adaptive","control"):raise ValueError("invalid treatment")
    p=Path(project).resolve();sp=Path(specification).resolve();out=Path(output).resolve()
    if out.exists() or any((d/".git").exists() for d in (out,*out.parents)):
        raise ValueError("new private output outside Git required")
    m,_=load_cinema(p);source=sha256(p);spec_hash=sha256(sp)
    spec=json.loads(sp.read_text(encoding="utf8"))
    if spec.get("schema")!="qaf_communication_media_v1" or spec.get("project_sha256")!=source:
        raise ValueError("communication spec must bind project hash")
    if not m.get("voice") or not 3<=m["duration"]<=120:raise ValueError("authorized voice and 3-120 second episode required")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".communication-") as temp:
        root=Path(temp)/"review";root.mkdir()
        for name,record in m["assets"].items():
            rel=Path(name)
            if rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.parts[0] in ("project.json","preview.mp4","preview.report.json","communication-report.json"):
                raise ValueError("unsafe or reserved asset path")
            dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists():raise ValueError("duplicate destination")
            shutil.copy2(local_asset(p.parent,name),dst)
            if sha256(dst)!=record["sha256"]:raise ValueError("asset changed")
        m=copy.deepcopy(m);m["adaptive_presentation"]=True
        for k in ("brand","picture","accessibility","audio","rights","claims","voice"):
            m.setdefault("reviews",{})[k]={"approved":False,"reviewer":"","at":""}
        voice=choose_voice(m,root,spec)
        charts=[];seen=set()
        for e in spec.get("graphs",[]):
            i=e["shot_index"]
            if not isinstance(i,int) or not 0<=i<len(m["shots"]) or i in seen:raise ValueError("invalid graph shot")
            if m["shots"][i]["layout"]!="headline":raise ValueError("charts require explicitly designated headline shot")
            seen.add(i)
            # Control retains exactly the same evidence, graph layout and reading gates.
            # Zero tolerance preserves original sample values, including extremes.
            e={**e,"epsilon":0.} if treatment=="control" else e
            charts.append(graph_asset(m,root,e,i,profile))
        # Existing conceptual VFX are retimed, not reimplemented.
        from .motion_graphics import retime_vfx
        vfx_plans=[];vfx_seen=set()
        for e in spec.get("vfx_motion",[]):
            i=e["shot_index"]
            if type(i) is not int or not 0<=i<len(m["shots"]) or i in vfx_seen:
                raise ValueError("invalid VFX motion shot")
            vfx_seen.add(i);shot=m["shots"][i]
            frames=round((shot["end"]-shot["start"])*m["fps"])
            shot["vfx"],plan=retime_vfx(shot.get("vfx"),e.get("events",[]),frames,
                                       gap=e.get("gap",0),reduced_motion=e.get("reduced_motion",False))
            vfx_plans.append({"shot_index":i,**plan})
        # Optional graphic replacement is explicit; ordinary shots use C11 typography.
        q=root/"project.json";validate_cinema(m,root);atomic_json(q,m)
        music=produce_music(q,preset=preset,seed=seed,adaptive=(treatment=="adaptive"),communication=(treatment=="adaptive"))
        render=render_cinema(q,root/"preview.mp4",profile=profile,cc=True,final=False)
        if sha256(p)!=source or sha256(sp)!=spec_hash:raise ValueError("source changed during render")
        gate=c.review_gate([0.],[1.],[True],{},False)
        report={"schema":"qaf_communication_media_report_v1","source_sha256":source,"spec_sha256":spec_hash,
            "treatment":treatment,"C11_C14":music["communication"],"C15_C16":voice,"C17_C19":charts,
            "C21_vfx":vfx_plans,"C19_renderer":"adaptive typography enabled","C20":gate,"render":render,"music":music,
            "voice_audit":voice_report(decode(local_asset(root,m["voice"]),16000),16000,m.get("subtitles",[])),
            "production_approved":False,"perceptual_advantage_demonstrated":False}
        atomic_json(root/"communication-report.json",report)
        if out.exists():raise ValueError("destination already exists")
        os.rename(root,out)
    return report
