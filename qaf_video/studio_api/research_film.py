"""60-second private acceptance film using original development artifacts.
No claims of photorealism, sport accuracy, independent test or neural voice.
"""
import json,math,os,subprocess,time
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from ..core import ASSETS,sha256,atomic_json,run
from ..audio import mix_audio,measure
from ..pipeline import delivery_check
from ..communication_research import simplify_series
from ..music_research.synthesis import render as score
from ..generative_research import elt_quality_cpu as quality,elt_membrane_cpu as membrane
from ..generative_research import elt_m01_cpu as angular,elt_m01_context as context
from ..generative_research.elt_spatial_cpu import fk
from ..generative_research import elt_neural_raster_cpu as raster
from ..generative_research import elt_neural_residual_cpu as residual
from ..generative_research import elt_camera_cpu as camera
from ..generative_research import elt_speech_timing_cpu as timing,elt_typography_cpu as typography
from ..generative_research import elt_editorial_cpu as editorial,elt_music_mix_cpu as music
from .research_bundle import verify,array

W,H,FPS=960,540,30
TRACKS=["M%02d"%i for i in range(1,13)]
SCENES=[
{"title":"El conocimiento guía la imagen","body":"Una arquitectura que compara modelos matemáticos y aprendizaje."},
{"title":"Comprender el movimiento","body":"Trayectorias observadas y predicciones, con geometría y contacto aproximado."},
{"title":"Comprender la materia","body":"Una membrana lineal: simulación completa frente a 64 modos."},
{"title":"Comunicar con precisión","body":"Encuadre, gráficos, texto, tiempo narrativo y música original."},
{"title":"Aprender sin perder estructura","body":"La referencia directa y las correcciones neuronales se comparan."},
{"title":"GoToGym | Cinema Lab","body":"Investigación en CPU. La evidencia decide qué método utilizar."}]
FONT=ASSETS/"fonts"/"DejaVuSans.ttf"
BOLD=ASSETS/"fonts"/"DejaVuSans-Bold.ttf"
@lru_cache(maxsize=64)
def font(n,b=False):return ImageFont.truetype(str(BOLD if b else FONT),n)
def load_bundle():
    p=Path(os.environ.get("CINEMA_MODEL_DIR","/nonexistent"))
    return p,verify(p)
def preflight():
    try:
        _,e=load_bundle()
        return {"available":True,"artifacts_verified":len(e["artifacts"]),"scope":"private development demo"}
    except (OSError,ValueError,KeyError,TypeError):
        return {"available":False,"artifacts_verified":0,"scope":"bundle missing or invalid"}

def timing_plan(p,scenes):
    sw=array(p,"timing_weights.npz","text_context",(7,))
    ew=array(p,"editorial_weights.npz","speech_context",(7,))
    estimates=[float(np.clip(timing.features(s["body"])[:7]@sw,.25,30)) for s in scenes]
    slots=[float(np.clip(timing.features(s["body"])[:7]@ew,.25,30))+2.154655385602845 for s in scenes]
    # The reading-speed floor is a separate editorial heuristic, not a
    # learned speech duration or human readability certification.
    floors=[max(4.,len(s["body"])/15.) for s in scenes]
    if max(floors)>10:raise ValueError("Onscreen reading budget exceeded")
    requested=[max(a,b,c) for a,b,c in zip(floors,estimates,slots)]
    return {"estimates":estimates,"slots":slots,"reading_floor_seconds":floors,
        "requested_hold_seconds":requested,"onscreen_hold_seconds":[min(10.,x) for x in requested],
        "hold_capped":[x>10 for x in requested],
        "speech_slot_fits":[max(a,b)<=10 for a,b in zip(estimates,slots)],
        "speech_excess_seconds":[max(0.,max(a,b)-10) for a,b in zip(estimates,slots)],
        "policy":"text_only_advisory_cap; actual spoken audio requires a new duration check"}

def compute(p,scenes):
    a,names,parents=fk((p/"motion.bvh").read_text())
    parents=np.array(parents);q=a-a[:,:1];v=np.diff(q,axis=0,prepend=q[:1]);j=np.arange(1,len(names))
    t=np.arange(30,min(len(a)-30,330))
    if len(t)<150:raise ValueError("Motion too short")
    # Match training feature extraction, including causal histories.
    angles,anames=angular.read_bvh(p/"motion.bvh")
    ax,_=angular.examples(angles,anames,cap=len(angles))
    ax=ax.reshape(-1,len(anames),15)[t-8].reshape(-1,15)
    pol=json.loads((p/"motion_reversal.json").read_text())
    mr=json.loads((p/"motion_report.json").read_text())["real_motion"]
    experts=mr["policies"]["reversal_joint"]["experts"]
    if len(experts)!=2:raise ValueError("Invalid selected experts")
    h=np.arange(1,angular.H+1);ridge9=array(p,"motion_weights.npz","ridge9",(9,4));ridge15=array(p,"motion_weights.npz","ridge15",(15,4))
    candidates={ "fixed_025":.25*ax[:,0,None]*h, "reversal":context.predict(ax,pol)[:,None]*ax[:,0,None]*h,
        "ridge9":ax[:,:9]@ridge9,"ridge15":ax@ridge15,"velocity_1":ax[:,0,None]*h}
    rev=(np.sum(ax[:,:7]*ax[:,1:8]<0,axis=1)>=2)
    ar=np.where(rev[:,None],candidates[experts[1]],candidates[experts[0]])
    ang=np.abs(ar[:,-1].reshape(len(t),-1)*30).mean(axis=1)
    local=array(p,"spatial_weights.npz","local",(13,3))
    sx=np.concatenate([v[t[:,None]-k,j] for k in range(4)]+[np.ones((len(t),len(j),1))],axis=2)
    spatial=q[t].copy();spatial[:,j]+=sx@local
    feet=[i for i,n in enumerate(names) if ("foot" in n.lower() or "toe" in n.lower()) and not n.endswith("_end")]
    if not feet:raise ValueError("No contact joints")
    f=a[:,feet];speed=np.linalg.norm(np.diff(f,axis=0,prepend=f[:1]),axis=2);height=f[:,:,1]-np.quantile(f[:30,:,1],.05)
    proxy=(height<.01)&(speed<.003)
    cx=np.stack([height[t],speed[t],speed[t-1],speed[t-2],proxy[t].astype(float),np.ones_like(height[t])],axis=2)
    contact=np.clip((cx@array(p,"spatial_weights.npz","contact_proxy",(6,1))).squeeze(-1),0,1)
    base,x,y,future,_=quality.features(a,parents,cap=len(a))
    ix=t-16;base,x,y,future=base[ix],x[ix],y[ix],future[ix]
    qw=array(p,"quality_weights.npz","local_0.01_tree",(4,4))
    pred=np.repeat(base[:,:,None,:],4,axis=2);pred[:,1:]+=np.einsum("njcb,bh->njhc",x[:,:,:,:4],qw)
    pred=quality.project(pred,base,parents)
    # Current envelope baseline, 10% margin (learned camera rejected).
    view=camera.VIEWS["oblique"];obs=camera.observation((base,x,y,future,parents),view,16/9)
    cam=camera.measurements(obs,16/9,margin=.1)
    # Run one learned camera comparator, never apply it to final shot.
    cw=array(p,"camera_weights.npz","oblique_horizontal_local_0.1",(9,3))
    cam_cmp=camera.measurements(obs,16/9,cw,False,0.)
    B=array(p,"membrane_weights.npz","sine_64_basis",(576,64));L=array(p,"membrane_weights.npz","sine_64_operator",(64,64))
    case=membrane.case(200,1200);full=membrane.full(case);reduced=membrane.reduced(case,B,L)
    err=membrane.errors(full,reduced,24)
    motion=np.sqrt(np.mean(np.sum(v[t]**2,axis=-1),axis=1))*30
    simplified=simplify_series(np.arange(len(motion)),motion,.025,preserve_extrema=False)
    g=np.asarray(simplified["indices"])
    gproposal=float(editorial.feats(motion)@array(p,"editorial_weights.npz","graph",(6,)))
    # Speech timing is advisory in this silent, text-led production.
    plan=timing_plan(p,scenes)
    estimates=plan["estimates"]
    slots=plan["slots"]
    holds=plan["onscreen_hold_seconds"]
    tw=array(p,"typography_weights.npz","relational",(11,))
    fit=[]
    for s in scenes:
        proposed=float(typography.features(s["title"],840,85)@tw)
        # Same trained proposal; exact check on actual font. Prefer largest feasible.
        ok=[int(k) for k in typography.SIZES if typography.layout(str(FONT),s["title"],int(k),840,85)[0]]
        if not ok:raise ValueError("Title does not fit")
        fit.append({"proposal":proposed,"largest_feasible":max(ok),"selected":max(k for k in ok if k<=40)})
    # Compare original 32px MLP with structure on actual development frames.
    with np.load(p/"raster_weights.npz",allow_pickle=False) as z:
        params=[z["quality_"+str(i)] for i in range(4)]
    n=min(40,len(t))
    rasters=[];scores=[]
    for i in np.linspace(0,len(t)-1,n,dtype=int):
        a0=np.repeat(raster.raster(base[i],parents,32)[None],4,axis=0)
        c=np.stack([raster.raster(pred[i,:,h],parents,32) for h in range(4)])
        truth=np.stack([raster.raster(future[i,:,h],parents,32) for h in range(4)])
        neural=raster.predict(raster.features(a0,c),params).reshape(c.shape)
        rasters.append((c[3],neural[3],truth[3]))
        scores.append([raster.measure(c,truth)[4:8].mean(),raster.measure(neural,truth)[4:8].mean()])
    # Run the actual residual checkpoint at its native 64px, as a fixed diagnostic.
    with np.load(p/"residual_weights.npz",allow_pickle=False) as z:
        rp=[z["quality_mlp22_"+str(i)] for i in range(4)]
    residual_metrics=[]
    for i in np.linspace(0,len(t)-1,min(20,len(t)),dtype=int):
        a0=np.repeat(raster.raster(base[i],parents,64)[None],4,axis=0)
        g64=np.stack([raster.raster(pred[i,:,h],parents,64) for h in range(4)])
        tr64=np.stack([raster.raster(future[i,:,h],parents,64) for h in range(4)])
        cor=np.clip(g64+.25*residual.residual(raster.features(a0,g64),rp).reshape(g64.shape),0,1)
        residual_metrics.append([raster.measure(g64,tr64)[4:8].mean(),raster.measure(cor,tr64)[4:8].mean()])
    rr=json.loads((p/"residual_report.json").read_text())
    rsel=rr["selected_by_probe"]
    # Residual is audited by actual report, not silently substituted into the chosen renderer.
    if rsel not in rr["validation"]:raise ValueError("Residual selection missing validation")
    ledger={
      "M01":{"status":"learned_executed","method":"reversal_joint angular policy","experts":experts},
      "M02":{"status":"learned_executed","method":"local spatial predictor"},
      "M03":{"status":"learned_executed_proxy","method":"contact_proxy; not ground truth"},
      "M04":{"status":"analytic_checkpoint_executed","method":"sine_64","error":err},
      "M05":{"status":"learned_executed","method":"local_0.01_tree, four horizons"},
      "M06":{"status":"analytic_selected","method":"current-envelope 10% margin; learned comparator diagnostic","evaluation_aspect":"16:9; display panels have independent aspect fits","baseline_metrics":cam.tolist(),"learned_comparator":cam_cmp.tolist()},
      "M07":{"status":"learned_executed_planning","method":"text_context duration","estimates":estimates,"voice_synthesized":False},
      "M08":{"status":"analytic_selected","method":"original DSP and exact gain policy; no speech"},
      "M09":{"status":"analytic_selected","method":"adaptive graph","samples":len(motion),"retained":len(g),"max_sample_error":simplified["max_sample_error"],"learned_budget_diagnostic":gproposal},
      "M10":{"status":"learned_proposal_exact_guard","method":"relational sizing and exact glyph bounds","sizes":fit,"runtime_font_sha256":sha256(FONT)},
      "M11":{"status":"learned_executed_planning","method":"context calibrated slots; not narrative quality","slots":slots,"onscreen_hold_seconds":holds,"timing_plan":plan},
      "M12":{"status":"analytic_selected_learned_comparator","method":"quality_tree direct vs MLP","development_clip_soft_iou":np.mean(scores,axis=0).tolist(),"residual_report_selection":rsel,"residual_inference_executed":True,"residual_fixed_comparator":"quality_mlp22_0.25","residual_64px_soft_iou":np.mean(residual_metrics,axis=0).tolist(),"residual_applied_to_output":False}}
    if not all(np.isfinite(z).all() for z in (ang,spatial,contact,pred,full,reduced,motion)):raise ValueError("Invalid inference")
    return locals()

def title(draw,s,size):
    ok,lines,box=typography.layout(str(FONT),s,int(size),840,85)
    if not ok:raise ValueError("Title layout")
    draw.multiline_text((60-box[0],65-box[1]),lines,font=font(size),fill="#f8f9fa",spacing=4)
def small(draw,text,x,y,color="#a8b1ba",size=18):
    draw.text((x,y),text,font=font(size),fill=color)
def bones(d,q,parents,cx,cy,scale,color,feet=(),contact=()):
    xy=q@camera.VIEWS["oblique"].T
    xy[:,1]*=-1
    xy-=((xy.min(axis=0)+xy.max(axis=0))/2)
    xy=xy*scale+[cx,cy]
    for k,p in enumerate(parents):
        if p>=0:d.line([tuple(xy[p]),tuple(xy[k])],fill=color,width=3)
    for k,z in zip(feet,contact):
        x,y=xy[k];d.ellipse((x-4,y-4,x+4,y+4),fill="#d4b46a" if z>=.5 else "#51616b")
def plot(d,values,x,y,w,h,indices=None,active=None):
    values=np.asarray(values);scale=max(float(np.max(abs(values))),1e-8);ii=np.arange(len(values)) if indices is None else indices
    points=[(x+w*k/max(1,len(values)-1),y+h*(1-float(values[k])/scale)) for k in ii]
    d.rectangle((x,y,x+w,y+h),outline="#30343a")
    if len(points)>1:d.line(points,fill="#0fbfb0",width=3)
    if active is not None:
        xx=x+w*active/max(1,len(values)-1);d.line((xx,y,xx,y+h),fill="#d4b46a",width=2)
def frame(k,c,scenes):
    i=k//300;t=k%300;z=t/300;im=Image.new("RGB",(W,H),"#101012");d=ImageDraw.Draw(im)
    small(d,"GOTOGYM / CINEMA LAB   •   INVESTIGACIÓN PRIVADA",60,22,"#d4b46a",15)
    title(d,scenes[i]["title"],min(40,c["fit"][i]["selected"]))
    ok,lines,box=typography.layout(str(FONT),scenes[i]["body"],20,840,65)
    if not ok:raise ValueError("Body layout")
    if t/30<c["holds"][i]:d.multiline_text((60-box[0],157-box[1]),lines,font=font(20),fill="#a8b1ba",spacing=4)
    n=len(c["t"]);r=min(n-1,int(z*n))
    if i==0:
        small(d,"M01 | Variación angular prevista a 133 ms",60,220,"#0fbfb0")
        plot(d,c["ang"],60,260,840,145,active=r)
        small(d,"Política contextual entrenada • grados medios",60,425)
    elif i==1:
        data=[c["base"][r],c["spatial"][r],c["pred"][r,:,3]]
        # Exact current envelope with 10% margin in each displayed panel.
        for q,cx,label,color in zip(data,(180,480,780),("Observado","Predicción 133 ms","Predicción 1 s"),("#f8f9fa","#0fbfb0","#d4b46a")):
            xy=q@camera.VIEWS["oblique"].T;span=np.ptp(xy,axis=0)
            scale=min(240/max(span[0],1e-8),215/max(span[1],1e-8))/1.1
            bones(d,q,c["parents"],cx,340,scale,color,c["feet"] if cx==480 else (),c["contact"][r] if cx==480 else ())
            small(d,label,cx-85,220,color,16)
        small(d,"Puntos dorados: indicador de contacto, no fuerzas medidas.",60,468,size=16)
    elif i==2:
        j=round(t*(len(c["full"])-1)/299);mx=max(float(np.max(abs(c["full"]))),1e-8)
        for field,cx,col,label in ((c["full"][j],240,"#f8f9fa","576 variables"),(c["reduced"][j],720,"#0fbfb0","64 modos")):
            grid=np.pad(field.reshape(24,24),1);x,y=np.meshgrid(np.linspace(-1,1,26),np.linspace(-1,1,26),indexing="ij")
            px=cx+100*(x-y);py=345+52*(x+y)-72*grid/mx
            small(d,label,cx-75,220,col)
            for a in range(26):d.line(list(zip(px[a],py[a])),fill=col,width=1);d.line(list(zip(px[:,a],py[:,a])),fill=col,width=1)
        small(d,"Error relativo: %.2f%% | simulación de 4 s ralentizada a 10 s"%(100*c["err"]["relative_rmse"]),60,455,size=16)
    elif i==3:
        small(d,"M09 | Gráfico adaptativo",60,220,"#0fbfb0")
        plot(d,c["motion"],60,260,520,150,c["g"],r)
        small(d,"%d → %d muestras"%(len(c["motion"]),len(c["g"])),60,425)
        small(d,"Tiempo de locución estimado",620,235,size=16)
        small(d,"%.2f s"%c["estimates"][i],620,267,"#f8f9fa",31)
        small(d,"Reserva calibrada estimada",620,325,size=16)
        small(d,"%.2f s"%c["slots"][i],620,355,"#d4b46a",28)
        small(d,"Texto: %.1f s | sin voz"%c["holds"][i],620,425,size=15)
    elif i==4:
        trip=c["rasters"][min(len(c["rasters"])-1,int(z*len(c["rasters"])))]
        for a,x,label in zip(trip,(90,390,690),("Estructural","Neuronal 32px","Referencia futura")):
            pic=Image.fromarray(np.uint8(np.clip(a,0,1)*255)).resize((180,180),Image.Resampling.NEAREST).convert("RGB")
            im.paste(pic,(x,255));small(d,label,x,220,size=16)
        small(d,"El modelo directo sigue siendo la referencia de desarrollo.",60,455,size=16)
    else:
        for idx,(key,val) in enumerate(c["ledger"].items()):
            x=60+(idx//6)*445;y=225+(idx%6)*39
            small(d,key+"  "+val["method"][:32],x,y,"#0fbfb0" if "learned" in val["status"] else "#d4b46a",15)
        small(d,"Prototipo científico • no validación comercial ni fotorrealismo",60,477,size=16)
    d.line((60,518,60+840*(k+1)/1800,518),fill="#0fbfb0",width=3)
    small(d,"CMU Graphics Lab Motion Capture Database • NSF EIA-0196217",60,493,size=12)
    return im

def assess_delivery(path):
    tech=delivery_check(path,30,60,(960,540),True)
    encoded=measure(path)
    loudness=float(encoded["input_i"]);peak=float(encoded["input_tp"])
    audio_ok=math.isfinite(loudness) and math.isfinite(peak) and abs(loudness+14)<=1.5 and peak<=-.8
    return tech,encoded,bool(tech["technical_passed"] and audio_ok)

def finalize_delivery(dest,silent,audio,out):
    """Bounded remux/encoded audio repair; never weaken the delivery gate."""
    attempts=[]
    candidate=dest/"delivery-candidate.mp4"
    correction=None
    for attempt in range(1,4):
        try:
            args=["ffmpeg","-nostdin","-y","-v","error","-i",silent,"-i",audio,
                  "-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000"]
            if correction is not None:
                args+=["-af",correction]
            args+=["-t","60","-movflags","+faststart",candidate]
            run(args,timeout=120)
            with candidate.open("rb") as stream:os.fsync(stream.fileno())
            tech,encoded,passed=assess_delivery(candidate)
            row={"attempt":attempt,"filter":correction,"technical":tech,"encoded_measurement":encoded,"passed":passed}
            attempts.append(row)
            atomic_json(dest/"delivery_diagnostics.json",{"passed":passed,"attempts":attempts})
            if passed:
                os.replace(candidate,out)
                return tech,encoded,attempts
            if tech["technical_passed"]:
                # Re-encode from the original lossless mix, not the previous AAC.
                # A lower true-peak target gives AAC headroom. Re-measure output.
                correction="loudnorm=I=-14:TP=-2.5:LRA=11"
                if attempt==2:correction="loudnorm=I=-14:TP=-3.5:LRA=11"
        except Exception as exc:
            attempts.append({"attempt":attempt,"filter":correction,"error":str(exc)[:2000],"passed":False})
            atomic_json(dest/"delivery_diagnostics.json",{"passed":False,"attempts":attempts})
    raise ValueError("Delivery failed; see delivery_diagnostics.json: "+json.dumps(attempts[-1],ensure_ascii=False))

def produce(dest,project,progress):
    p,provenance=load_bundle();scenes=project["scenes"]
    if len(scenes)!=6 or project["duration"]!=60 or project["format"]!="horizontal":raise ValueError("Research film must be 60s horizontal, six scenes")
    started=time.monotonic();c=compute(p,scenes)
    # Real original DSP, analytic gain oracle (voice absent); do not claim ducking.
    sound=score(dest/"score",preset="coastal_pulse",seconds=60,sample_rate=24000,seed=22)
    preview=dest/"score"/"preview.wav"
    m=music.rms(music.pcm(preview.read_bytes()))
    voice=np.zeros_like(m);g=music.oracle(voice,m)
    mw=array(p,"mix_weights.npz","relational",(7,))
    cmp=np.clip(music.design(voice,m,True)@mw,0,.18)
    c["ledger"]["M08"].update(gain=float(g[0]),learned_comparator_mean=float(cmp.mean()),speech_ducking=False)
    audio=dest/"mix.wav";ar=mix_audio(audio,seconds=60,music=preview,profile={"gains":{"music":float(g[0])}})
    silent=dest/"picture.mp4";out=dest/"video.mp4"
    enc=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","960x540","-r","30","-i","pipe:0","-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(silent)],stdin=subprocess.PIPE)
    try:
        for k in range(1800):
            enc.stdin.write(frame(k,c,scenes).tobytes())
            if k%30==0:progress(.85*k/1800)
        enc.stdin.close()
        if enc.wait(timeout=120):raise RuntimeError("Encoder failure")
    finally:
        if enc.poll() is None:enc.kill();enc.wait()
    tech,encoded,attempts=finalize_delivery(dest,silent,audio,out)
    progress(1.0)
    report={"technical":tech,"output_sha256":sha256(out),"frames":1800,"seconds":60,"fps":30,"resolution":[960,540],"audio":ar,"encoded_measurement":encoded,"delivery_attempts":attempts,"wall_seconds":time.monotonic()-started}
    atomic_json(dest/"evidence.json",{"scope":"private_research_acceptance","project_revision":project["revision"],
       "methods":c["ledger"],"artifact_provenance":provenance,"technical":report,"human_review":"pending",
       "production_approved":False,"phase_controller_used":False,"cinematic_model_trained":False,
       "limitations":["development CMU motion; not independent test","grayscale skeleton raster, not photorealistic generation","no synthesized voice; timing estimates only; any capped speech slot is not speech-certified","residual checkpoint evaluated as fixed comparator, not promoted","camera and music analytical references retained","no actor release or commercial authorization"]})
    silent.unlink()
    return report

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--render",action="store_true")
    mode.add_argument("--inspect",type=Path,help="inspect an existing failed MP4; not an acceptance certificate")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.inspect is not None:
        tech,encoded,passed=assess_delivery(args.inspect)
        args.out.mkdir(parents=True,exist_ok=False)
        diagnostic={"technical":tech,"encoded_measurement":encoded,"passed":passed,"scope":"delivery inspection only; no inference provenance"}
        atomic_json(args.out/"delivery_diagnostics.json",diagnostic)
        print(json.dumps(diagnostic,indent=2))
        raise SystemExit(0 if passed else 1)
    if args.render:
        args.out.mkdir(parents=True,exist_ok=False)
        project={"scenes":SCENES,"duration":60,"format":"horizontal","revision":1}
        report=produce(args.out,project,lambda v:print("RENDER_PROGRESS %.1f%%"%(100*v),flush=True))
        print(json.dumps({"result":"PASS_REAL_RESEARCH_RENDER","report":report,"production_approved":False},indent=2))
        raise SystemExit(0)
    path,provenance=load_bundle()
    c=compute(path,SCENES)
    # Check original music weights schema before deployment as well.
    array(path,"mix_weights.npz","relational",(7,))
    args.out.mkdir(parents=True,exist_ok=False)
    for i in range(6):frame(i*300+90,c,SCENES).save(args.out/("scene-%d.png"%(i+1)))
    atomic_json(args.out/"check.json",{"bundle":provenance,"methods":c["ledger"],"scope":"actual checkpoint inference and six sampled frames; complete MP4 not rendered","music_rendered":False,"production_approved":False})
    print(json.dumps({"artifacts":len(provenance["artifacts"]),"motion_frames":len(c["t"]),"methods":c["ledger"],"result":"PASS_REAL_CHECKPOINT_INFERENCE_AND_SAMPLE_FRAMES","full_video_rendered":False},indent=2))
