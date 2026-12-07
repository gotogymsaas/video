"""Private cinematic assembly. No image/video synthesis, paid calls or implicit fallback.

Operator-imported motion footage is bound to a project revision and scene brief.
The director is a deterministic draft, not an LLM. Human review is mandatory.
"""
from __future__ import annotations
import hashlib,json,math,os,re,shutil,tempfile
from pathlib import Path
from ..core import atomic_json,digest,probe,run,require
from ..pipeline import delivery_check
from ..audio import measure,mix_audio,procedural_score

MAX_CLIP=32*1024*1024
MAX_IMAGE=8*1024*1024
MAX_MEDIA=512*1024*1024
FPS=30
ROLES=("Presentación del mundo","Presentación del personaje","Desarrollo de la acción",
       "Demostración del concepto","Resolución narrativa","Cierre")
def hashfile(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def draft(purpose,seconds):
    """Extract explicitly timed or separated instructions; otherwise produce editable shot roles."""
    n={5:1,15:3,30:3,60:6}[seconds]
    blocks=re.split(r"(?m)^\s*(?:\d{1,2}:\d{2}\s*[–—-]\s*\d{1,2}:\d{2}|\d{1,2}\s*[–—-]\s*\d{1,2}\s*(?:segundos|s))\s*[:.]?\s*",purpose)
    explicit=[b.strip() for b in blocks[1:] if b.strip()]
    # Preserve the full purpose separately. Never silently replace it with fixed science text.
    if len(explicit)==n: parts=explicit
    else:
        paragraphs=[x.strip() for x in re.split(r"\n\s*\n",purpose) if x.strip()]
        parts=paragraphs if len(paragraphs)==n else [purpose]*n
    labels=[ROLES[0]] if n==1 else [ROLES[0],ROLES[2],ROLES[-1]] if n==3 else list(ROLES)
    return [{"title":label,"body":part[:2000]} for label,part in zip(labels,parts)]
def frames(p,i):
    n=len(p["scenes"]);total=p["duration"]*FPS
    return round(total*(i+1)/n)-round(total*i/n)
def scene_key(p,i):
    return digest({"purpose":p["purpose"],"audience":p["audience"],"duration":p["duration"],"format":p["format"],"scene":p["scenes"][i],"index":i})
def media_root(base,p):
    return base/"cinematic-media"/p["id"]/str(p["revision"])
def file_paths(base,p,i):
    d=media_root(base,p)
    return d/("%d.mp4"%i),d/("%d.json"%i)
def reference_paths(base,p,i):
    d=media_root(base,p)
    return d/("reference-%d.png"%i),d/("reference-%d.json"%i)
def reference(base,p,i):
    target,meta=reference_paths(base,p,i)
    try:
        row=json.loads(meta.read_text())
        if row["scene_key"]==scene_key(p,i) and row["rights_attested_by_operator"] is True and target.is_file() and hashfile(target)==row["sha256"]:return row
    except Exception:pass
    return None
def attach_reference(base,p,i,stream,n):
    from PIL import Image,ImageOps
    import io
    require(p["style"]=="cinematic" and 0<=i<len(p["scenes"]),"INVALID_SCENE")
    require(0<n<=MAX_IMAGE,"IMAGE_SIZE_LIMIT")
    require(shutil.disk_usage(base).free>=512*1024*1024+MAX_IMAGE,"SPACE_LIMIT")
    d=media_root(base,p);d.mkdir(mode=0o700,parents=True,exist_ok=True)
    raw=stream.read(n);require(len(raw)==n,"INCOMPLETE_UPLOAD")
    with Image.open(io.BytesIO(raw)) as im:
        require(im.format in ("PNG","JPEG","WEBP") and not getattr(im,"is_animated",False),"INVALID_IMAGE")
        require(128<=im.width<=4096 and 128<=im.height<=4096 and im.width*im.height<=12_000_000,"INVALID_IMAGE_DIMENSIONS")
        im=ImageOps.exif_transpose(im).convert("RGB");im.thumbnail((1920,1920))
        target,meta=reference_paths(base,p,i)
        fd,name=tempfile.mkstemp(prefix=".reference-",suffix=".png",dir=d);os.close(fd);tmp=Path(name)
        try:
            im.save(tmp,"PNG")
            require(tmp.stat().st_size<=MAX_IMAGE,"IMAGE_SIZE_LIMIT")
            store=base/"cinematic-media"
            require(sum(x.stat().st_size for x in store.rglob("*") if x.suffix in (".mp4",".png"))<=MAX_MEDIA,"MEDIA_QUOTA")
            row={"sha256":hashfile(tmp),"original_sha256":hashlib.sha256(raw).hexdigest(),"scene_key":scene_key(p,i),"size":list(im.size),"rights_attested_by_operator":True}
            os.replace(tmp,target);atomic_json(meta,row)
            return row
        finally:tmp.unlink(missing_ok=True)
def inspect_clip(path,seconds):
    data=probe(path)
    v=next((s for s in data.get("streams",[]) if s.get("codec_type")=="video"),None)
    require(v is not None and v.get("codec_name") in ("h264","hevc","av1","vp9"),"UNSUPPORTED_VIDEO")
    require(not v.get("disposition",{}).get("attached_pic"),"STILL_IMAGE")
    w,h=int(v["width"]),int(v["height"])
    require(320<=w<=3840 and 180<=h<=2160 and w*h<=3840*2160,"UNSUPPORTED_RESOLUTION")
    length=float(data["format"]["duration"])
    require(math.isfinite(length) and seconds-.001<=length<=90,"CLIP_TOO_SHORT_OR_LONG")
    # Sparse luma motion check detects exact stills, not human motion or semantic quality.
    import subprocess,numpy as np
    sample=subprocess.run(["ffmpeg","-nostdin","-v","error","-threads","1","-i",str(path),
       "-t",str(seconds),"-an","-vf","fps=2,scale=64:36,format=gray","-f","rawvideo","pipe:1"],
       capture_output=True,check=True,timeout=60).stdout
    a=np.frombuffer(sample,dtype=np.uint8).reshape(-1,64*36).astype(np.float32)
    require(len(a)>=2 and float(np.max(np.mean(np.abs(np.diff(a,axis=0)),axis=1)))>=.25,"NO_OBSERVED_MOTION")
    return {"seconds":length,"source_size":[w,h],"codec":v["codec_name"],
            "audio_present":any(s.get("codec_type")=="audio" for s in data["streams"]),
            "motion_check":"sparse luma variation only; no semantic or physical validation"}
def attach(base,p,i,stream,n,origin):
    require(p["style"]=="cinematic" and 0<=i<len(p["scenes"]),"INVALID_SCENE")
    require(origin in ("recorded","external_generated"),"SOURCE_REQUIRED")
    require(0<n<=MAX_CLIP,"CLIP_SIZE_LIMIT")
    d=media_root(base,p);d.mkdir(mode=0o700,parents=True,exist_ok=True)
    store=base/"cinematic-media"
    require(sum(x.stat().st_size for x in store.rglob("*") if x.suffix in (".mp4",".png"))+n<=MAX_MEDIA,"MEDIA_QUOTA")
    require(shutil.disk_usage(base).free>=512*1024*1024+n,"SPACE_LIMIT")
    target,meta=file_paths(base,p,i)
    fd,name=tempfile.mkstemp(prefix=".upload-",suffix=".mp4",dir=d);tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            remaining=n
            while remaining:
                b=stream.read(min(remaining,1048576))
                require(bool(b),"INCOMPLETE_UPLOAD")
                f.write(b);remaining-=len(b)
        info=inspect_clip(tmp,frames(p,i)/FPS)
        row={"sha256":hashfile(tmp),"bytes":n,"scene_key":scene_key(p,i),"origin":origin,
             "rights_attested_by_operator":True,"source_identity_verified":False,"media":info}
        os.replace(tmp,target)
        atomic_json(meta,row)
        return row
    finally:tmp.unlink(missing_ok=True)
def assets(base,p):
    rows=[]
    for i in range(len(p["scenes"])):
        target,meta=file_paths(base,p,i)
        try:
            row=json.loads(meta.read_text())
            require(row["scene_key"]==scene_key(p,i) and row["rights_attested_by_operator"] is True,"STALE_MEDIA")
            require(target.is_file() and target.stat().st_size==row["bytes"] and hashfile(target)==row["sha256"],"MEDIA_CHANGED")
            rows.append(row)
        except (OSError,ValueError,KeyError,TypeError):rows.append(None)
        except Exception:rows.append(None)
    return rows
def preflight(base,p,tools,space):
    rows=assets(base,p) if base is not None else [None]*len(p["scenes"])
    return {"can_render":bool(tools and space and all(rows)),"profile":"landscape-proxy" if p["format"]=="horizontal" else "proxy",
            "fps":FPS,"duration":p["duration"],"scope":"imported_motion_assembly","required_weights_supported":False,
            "assets":rows,"references":[reference(base,p,i) if base is not None else None for i in range(len(rows))],"methods":[{"name":"Director","status":"editable_deterministic_draft"},
             {"name":"IA generadora de imágenes / video","status":"not_connected"},
             {"name":"Clips de movimiento autorizados","status":f"{sum(r is not None for r in rows)}/{len(rows)}"},
             {"name":"Voz / labios","status":"source_audio_only; no lip-sync certification"},
             {"name":"Especialistas QAF","status":"not_invoked_in_cinematic_assembly"}]}
def produce(dest,p,base,expected,progress):
    rows=assets(base,p)
    require(all(rows) and rows==expected,"MEDIA_CHANGED_AFTER_QUEUE")
    w,h=(960,540) if p["format"]=="horizontal" else (540,960)
    names=[]
    # Copy exact accepted bytes into the private job directory, then normalize.
    for i,row in enumerate(rows):
        src,_=file_paths(base,p,i);local=dest/("input-%d.mp4"%i)
        shutil.copyfile(src,local);require(hashfile(local)==row["sha256"],"MEDIA_CHANGED_AFTER_QUEUE")
        count=frames(p,i);sec=count/FPS
        out=dest/("shot-%02d.mp4"%i);names.append(out.name)
        run(["ffmpeg","-y","-v","error","-threads","1","-i",local,"-an",
             "-vf",f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p",
             "-frames:v",str(count),"-c:v","libx264","-threads","2","-preset","veryfast","-crf","20",
             "-video_track_timescale","30000",out],timeout=120)
        info=probe(out,True);v=next(s for s in info["streams"] if s["codec_type"]=="video")
        require(int(v["nb_read_frames"])==count,"SOURCE_FRAME_SHORTAGE")
        aud=dest/("audio-%02d.wav"%i)
        args=["ffmpeg","-y","-v","error"]
        if row["media"]["audio_present"]:args+=["-i",local,"-map","0:a:0","-af","apad"]
        else:args+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        run(args+["-t",str(sec),"-ar","48000","-ac","2","-c:a","pcm_s16le",aud],timeout=90)
        local.unlink()
        progress(.6*(i+1)/len(rows))
    concat=dest/"shots.txt";concat.write_text("".join("file "+n+"\n" for n in names))
    silent=dest/"picture.mp4"
    run(["ffmpeg","-y","-v","error","-f","concat","-safe","1","-i",concat,"-c","copy",silent],timeout=90)
    al=dest/"audio.txt";al.write_text("".join("file audio-%02d.wav\n"%i for i in range(len(rows))))
    voice=dest/"source.wav"
    run(["ffmpeg","-y","-v","error","-f","concat","-safe","1","-i",al,"-c","copy",voice],timeout=90)
    music=dest/"music.wav";procedural_score(music,p["duration"])
    mix=dest/"mix.wav"
    # Keep source audio (speech not detected or verified), duck original music under it.
    ar=mix_audio(mix,p["duration"],voice=voice if any(r["media"]["audio_present"] for r in rows) else None,music=music)
    candidate=dest/"candidate.mp4";attempts=[]
    for filt in (None,"loudnorm=I=-14:TP=-2.5:LRA=11","loudnorm=I=-14:TP=-3.5:LRA=11"):
        cmd=["ffmpeg","-y","-v","error","-i",silent,"-i",mix,"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-ar","48000","-b:a","192k"]
        if filt:cmd+=["-af",filt]
        run(cmd+["-t",str(p["duration"]),"-movflags","+faststart",candidate],timeout=90)
        tech=delivery_check(candidate,FPS,p["duration"],(w,h),True);enc=measure(candidate)
        ok=tech["technical_passed"] and abs(float(enc["input_i"])+14)<=1.5 and float(enc["input_tp"])<=-.8
        attempts.append({"technical":tech,"audio":enc,"passed":ok})
        if ok:break
    require(ok,"DELIVERY_FAILED")
    out=dest/"video.mp4";os.replace(candidate,out)
    atomic_json(dest/"evidence.json",{"scope":"imported_motion_assembly","project_revision":p["revision"],
        "purpose_sha256":digest(p["purpose"]),"scenes":rows,"reference_images":[reference(base,p,i) for i in range(len(rows))],"reference_conditioning_verified":False,"director":"deterministic editable draft",
        "methods":{"picture":"operator-imported video clips","audio":"source audio and original procedural score",
        "neural_image_generation":False,"neural_video_generation":False,"qaf_checkpoints_invoked":False,
        "voice_synthesis":False,"lip_sync_verified":False},"technical":{"technical":tech,"output_sha256":hashfile(out),
        "frames":p["duration"]*FPS,"fps":FPS,"resolution":[w,h],"seconds":p["duration"],"audio":ar,
        "delivery_attempts":attempts},"production_approved":False,"human_review":"pending"})
    for path in [silent,voice,mix,music,concat,al]+[dest/n for n in names]+[dest/("audio-%02d.wav"%i) for i in range(len(rows))]:
        path.unlink(missing_ok=True)
    progress(1.)
