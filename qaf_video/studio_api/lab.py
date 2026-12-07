"""Single-instance private Cinema Lab pilot. Durable JSON on persistent /home.
No user-controlled paths, commands, URLs or model execution. Not scale-out.
"""
from __future__ import annotations
import base64, contextlib, fcntl, hashlib, hmac, json, os, re, secrets, shutil, signal, subprocess, sys, time, uuid
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.util import FileWrapper
from ..core import atomic_json, digest, sha256

WEB=Path(__file__).resolve().parent/"web"
STATES={"queued","running","verifying","cancel_requested","ready_for_review","failed","cancelled","rejected"}
LIMIT=256*1024
PURPOSE_LIMIT=20000
MAX_JOBS=30
MAX_PROJECTS=40
MAX_SECONDS=900
def root():
    p=Path(os.environ.get("CINEMA_DATA_DIR","/home/cinema-lab-data")).resolve()
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    return p
@contextlib.contextmanager
def lock(name="state",nonblocking=False):
    # Shared filesystem must support advisory locking. Fail closed on errors.
    with (root()/("."+name+".lock")).open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|(fcntl.LOCK_NB if nonblocking else 0))
        try:yield
        finally:fcntl.flock(f,fcntl.LOCK_UN)
def uid():
    return uuid.uuid4().hex
def valid_id(s):
    return isinstance(s,str) and re.fullmatch("[0-9a-f]{32}",s) is not None
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def owner_dir(owner):
    p=root()/hashlib.sha256(owner.encode()).hexdigest()
    p.mkdir(mode=0o700,exist_ok=True)
    return p
def record(owner,kind,id):
    if not valid_id(id):raise APIError(404,"NOT_FOUND")
    return owner_dir(owner)/kind/(id+".json")
def get(owner,kind,id):
    p=record(owner,kind,id)
    if not p.is_file():raise APIError(404,"NOT_FOUND")
    return p,read(p)
def records(owner,kind):
    return sorted([read(p) for p in (owner_dir(owner)/kind).glob("*.json")],key=lambda x:x["updated"],reverse=True)
class APIError(Exception):
    def __init__(self,status,code):self.status=status;self.code=code
def fail(condition,code="INVALID_INPUT",status=400):
    if not condition:raise APIError(status,code)
def clean(s,maxlen):
    fail(isinstance(s,str))
    s=s.strip()
    fail(0<len(s)<=maxlen and not any(ord(c)<32 and c!="\n" for c in s),"INVALID_TEXT")
    return s
def principal(env):
    # Easy Auth strips external spoofed headers and injects validated claims.
    # Never serve directly on a public socket outside App Service auth.
    # IP-only mode relies on App Service main-site default-Deny restrictions.
    # Never enable this on a standalone or public listener.
    if os.environ.get("CINEMA_AUTH_MODE")=="lab_ip":
        fail(os.environ.get("WEBSITE_SITE_NAME")=="gotogym-cinema-studio" and os.environ.get("CINEMA_IP_GATE_CONFIRMED")=="1","AUTH_NOT_CONFIGURED",503)
        return "private-lab:operator"
    if os.environ.get("CINEMA_AUTH_MODE")=="lab_basic":
        expected=os.environ.get("CINEMA_LAB_PASSWORD_SHA256","")
        fail(re.fullmatch("[0-9a-f]{64}",expected) is not None,"AUTH_NOT_CONFIGURED",503)
        try:
            header=env.get("HTTP_AUTHORIZATION","")
            if not header.startswith("Basic ") or len(header)>1024:raise ValueError()
            user,pw=base64.b64decode(header[6:],validate=True).decode().split(":",1)
        except Exception:raise APIError(401,"AUTH_REQUIRED")
        fail(user=="cinema" and hmac.compare_digest(hashlib.sha256(pw.encode()).hexdigest(),expected),"AUTH_REQUIRED",401)
        return "private-lab:operator"
    tenant=os.environ.get("CINEMA_TENANT_ID","").lower()
    allowed=set(os.environ.get("CINEMA_ALLOWED_OIDS","").lower().split(","))
    fail(bool(tenant and "" not in allowed), "AUTH_NOT_CONFIGURED",503)
    try:
        raw=env.get("HTTP_X_MS_CLIENT_PRINCIPAL","")
        if not raw or len(raw)>32768:raise ValueError()
        p=json.loads(base64.b64decode(raw,validate=True))
        claims={c["typ"]:c["val"] for c in p["claims"]}
        tid=claims.get("tid",claims.get("http://schemas.microsoft.com/identity/claims/tenantid","")).lower()
        oid=claims.get("oid",claims.get("http://schemas.microsoft.com/identity/claims/objectidentifier","")).lower()
    except Exception:raise APIError(401,"AUTH_REQUIRED")
    fail(p.get("auth_typ")=="aad" and tid==tenant and oid in allowed and bool(oid),"ACCESS_DENIED",403)
    return tid+":"+oid
def csrf(owner):
    secret=os.environ.get("CINEMA_CSRF_SECRET","")
    fail(len(secret)>=32,"AUTH_NOT_CONFIGURED",503)
    return hmac.new(secret.encode(),owner.encode(),hashlib.sha256).hexdigest()
def mutate(env,owner):
    origin=os.environ.get("CINEMA_ORIGIN","")
    fail(origin.startswith("https://") and env.get("HTTP_ORIGIN")==origin,"ORIGIN_DENIED",403)
    fail(hmac.compare_digest(env.get("HTTP_X_CINEMA_CSRF",""),csrf(owner)),"CSRF_DENIED",403)
def body(env):
    try:n=int(env.get("CONTENT_LENGTH") or "0")
    except ValueError:raise APIError(400,"INVALID_LENGTH")
    fail(0<n<=LIMIT,"BODY_LIMIT",413)
    fail(env.get("CONTENT_TYPE","").split(";")[0]=="application/json","JSON_REQUIRED",415)
    try:d=json.loads(env["wsgi.input"].read(n))
    except Exception:raise APIError(400,"INVALID_JSON")
    fail(isinstance(d,dict))
    return d
def now():return time.time()
def payload(d):
    fail(set(d)<={"purpose","audience","duration","format","style","scenes"})
    purpose=clean(d.get("purpose"),PURPOSE_LIMIT)
    audience=clean(d.get("audience","Equipo interno"),80)
    seconds=d.get("duration");fmt=d.get("format");style=d.get("style","scientific")
    fail(type(seconds)==int and seconds in ((5,15,30) if style=="automatic" else (5,15,30,60) if style=="cinematic" else (15,30,60)) and fmt in ("horizontal","vertical") and style in ("scientific","sport","editorial","research","cinematic","automatic"))
    scenes=d.get("scenes")
    if style=="research":
        from .research_film import SCENES
        fail(seconds==60 and fmt=="horizontal","RESEARCH_REQUIRES_60_HORIZONTAL")
        if scenes is None:scenes=SCENES
        fail(isinstance(scenes,list) and len(scenes)==6,"RESEARCH_REQUIRES_SIX_SCENES")
    if style=="automatic":
        from .automatic_cinema import plan
        # Automatic projects always derive their scenes from the brief, never from legacy cards.
        scenes=plan(purpose,seconds)
    if style=="cinematic" and scenes is None:
        from .cinematic_assembly import draft
        scenes=draft(purpose,seconds)
    if scenes is None:
        scenes=[{"title":purpose[:72],"body":"Introducción al propósito."},{"title":"La idea central","body":"Describe el conocimiento que quieres comunicar."},{"title":"Demostración","body":"Añade una explicación verificable."},{"title":"Conclusión","body":"Resume el aprendizaje principal."}]
    fail(isinstance(scenes,list) and (1 if style in ("cinematic","automatic") and seconds==5 else 2)<=len(scenes)<=6)
    if style=="cinematic" and seconds==5:fail(len(scenes)==1,"PILOT_REQUIRES_ONE_SHOT")
    result=[]
    for s in scenes:
        fail(isinstance(s,dict) and set(s)=={"title","body"})
        result.append({"title":clean(s["title"],72),"body":clean(s["body"],2000 if style in ("cinematic","automatic") else 130)})
    return dict(purpose=purpose,audience=audience,duration=seconds,format=fmt,style=style,scenes=result)
def preflight(p,owner=None):
    tools=all(shutil.which(x) for x in ("ffmpeg","ffprobe"))
    available=shutil.disk_usage(root()).free>=512*1024*1024
    if p["style"]=="automatic":
        from .automatic_cinema import readiness
        return readiness(p,tools,available)
    if p["style"]=="cinematic":
        from .cinematic_assembly import preflight as cp
        return cp(owner_dir(owner) if owner is not None else None,p,tools,available)
    if p["style"]=="research":
        from .research_film import preflight as rp,TRACKS
        r=rp()
        return {"can_render":tools and available and r["available"],"profile":"landscape-proxy","fps":30,"duration":60,"scope":"private_research_acceptance","required_weights_supported":r["available"],"methods":[{"name":k,"status":"available_for_research" if r["available"] else "bundle_unavailable"} for k in TRACKS],"bundle":r}
    return {"can_render":tools and available,"ffmpeg_available":tools,"space_available":available,
      "profile":"landscape-proxy" if p["format"]=="horizontal" else "proxy","fps":12,
      "duration":p["duration"],"scope":"conceptual_preview","required_weights_supported":False,
      "methods":[{"name":"Composición y cámara","status":"analytic_available"},{"name":"Música original DSP","status":"analytic_available"},{"name":"Tipografía y animación de gráficos","status":"analytic_available"},{"name":"Checkpoints originales","status":"blocked_not_integrated"},{"name":"Narración de voz","status":"not_available"}]}
def public_job(j):
    result={k:v for k,v in j.items() if k not in ("owner","request_hash","key","snapshot","media_snapshot")}
    p=j.get("snapshot",{})
    result["mode"]=p.get("style",result.get("mode","unknown"))
    result["purpose_preview"]=p.get("purpose","")[:120]
    result["duration"]=p.get("duration")
    return result
def queue(owner,d,key):
    fail(isinstance(key,str) and re.fullmatch("[A-Za-z0-9_-]{16,80}",key) is not None,"IDEMPOTENCY_REQUIRED")
    fail(set(d)=={"project_id","revision","required_methods","accept_conceptual"})
    fail(d["accept_conceptual"] is True,"CONCEPTUAL_CONSENT_REQUIRED",409)
    h=digest(d)
    with lock():
        jobs=records(owner,"jobs")
        for j in jobs:
            if j["key"]==key:
                fail(j["request_hash"]==h,"IDEMPOTENCY_CONFLICT",409)
                return j
        _,p=get(owner,"projects",d["project_id"])
        fail(type(d["revision"])==int and d["revision"]==p["revision"],"REVISION_CONFLICT",412)
        from .research_film import TRACKS
        fail(d["required_methods"]==(TRACKS if p["style"]=="research" else []),"REQUIRED_MODEL_UNAVAILABLE",409)
        readiness=preflight(p,owner) if p["style"]=="cinematic" else preflight(p)
        fail(readiness["can_render"],"GENERATOR_NOT_READY" if p["style"]=="automatic" else "CINEMATIC_MEDIA_REQUIRED" if p["style"]=="cinematic" else "PREFLIGHT_BLOCKED",409)
        fail(len(jobs)<MAX_JOBS,"LAB_JOB_QUOTA",409)
        # One active job across lab; no unbounded queue or paid scale-out.
        for q in root().glob("*/jobs/*.json"):
            fail(read(q)["state"] not in ("queued","running","verifying","cancel_requested"),"LAB_BUSY",409)
        j=dict(id=uid(),owner=owner,key=key,request_hash=h,project_id=p["id"],revision=p["revision"],snapshot=p,
               state="queued",stage="En cola",updated=now(),created=now(),attempt=0,progress=None,mode=p["style"])
        if p["style"]=="cinematic":j["media_snapshot"]=readiness["assets"]
        atomic_json(record(owner,"jobs",j["id"]),j)
        return j
def update_job(path,**fields):
    with lock():
        j=read(path)
        if j["state"]=="cancel_requested" and fields.get("state") not in ("cancelled","failed"):
            return j
        j.update(fields,updated=now())
        atomic_json(path,j)
        return j
def output_dir(owner,id):
    return owner_dir(owner)/"outputs"/id
def render_child(path):
    from ..audio import procedural_score
    from ..pipeline import render_project,storyboard
    j=read(path);p=j["snapshot"];dest=output_dir(j["owner"],j["id"]);dest.mkdir(parents=True,exist_ok=True)
    if p["style"]=="research":
        from .research_film import produce
        produce(dest,p,lambda v:update_job(path,stage="Render experimental",progress=float(v)))
        update_job(path,state="verifying",stage="Verificando archivo",progress=None)
        return
    if p["style"]=="automatic":
        from .automatic_cinema import produce
        produce(dest,p,lambda stage,v:update_job(path,stage=stage,progress=float(v)))
        update_job(path,state="verifying",stage="Verificando archivo",progress=None)
        return
    if p["style"]=="cinematic":
        from .cinematic_assembly import produce
        produce(dest,p,owner_dir(j["owner"]),j["media_snapshot"],lambda v:update_job(path,stage="Montaje cinematográfico",progress=float(v)))
        update_job(path,state="verifying",stage="Verificando archivo",progress=None)
        return
    # No external sources or synthetic claims. User's text is editorial draft.
    music=dest/"music.wav";procedural_score(music,p["duration"])
    fps=12;total=p["duration"]*fps;n=len(p["scenes"]);shots=[]
    for i,s in enumerate(p["scenes"]):
        shots.append(dict(start=round(total*i/n)/fps,end=round(total*(i+1)/n)/fps,
             title=s["title"],body=s["body"],eyebrow="ESCENA "+str(i+1),kind="image",
             nodes=[],card="",claim_ids=[]))
    m={"schema":"qaf_video_project_v1","title":p["purpose"][:100],"duration":p["duration"],"fps":fps,
       "mode":"conceptual","label":"CINEMA LAB / BORRADOR CONCEPTUAL","shots":shots,"music":"music.wav","subtitles":[],
       "claims":{},"reviews":{},"assets":{"music.wav":{"origin":"qaf_video.audio.procedural_score","rights":"original procedural score; editorial review pending","sha256":sha256(music)}}}
    atomic_json(dest/"project.json",m)
    profile=preflight(p)["profile"]
    # Verify layout before expensive render.
    storyboard(dest/"project.json",dest/"storyboard.png",profile)
    def progress(v):
        update_job(path,stage="Renderizando",progress=float(v) if v<.85 else None)
    report=render_project(dest/"project.json",dest/"video.mp4",profile=profile,final=False,progress=progress)
    if not report["technical"]["technical_passed"]:raise RuntimeError("VERIFY_FAILED")
    update_job(path,state="verifying",stage="Verificando archivo",progress=None)
    atomic_json(dest/"evidence.json",{"scope":"conceptual_preview","project_revision":p["revision"],
      "methods":[{"name":"Composición de timeline","status":"analytic_executed","function":"qaf_video.pipeline.render_project"},
                 {"name":"Música original","status":"analytic_executed","function":"qaf_video.audio.procedural_score"},
                 {"name":"Tipografía y animación editorial","status":"analytic_executed","function":"qaf_video.render.compositor.Movie"},
                 {"name":"Checkpoints originales","status":"not_invoked"},
                 {"name":"Narración","status":"not_invoked"}],
      "technical":report,"human_review":"pending","production_approved":False})
def worker_once():
    with lock():
        # A previous worker process died; resume one attempt, otherwise fail.
        rows=sorted(root().glob("*/jobs/*.json"),key=lambda p:p.stat().st_mtime)
        path=None
        for p in rows:
            j=read(p)
            if j["state"]=="cancel_requested":
                shutil.rmtree(output_dir(j["owner"],j["id"]),ignore_errors=True)
                j.update(state="cancelled",stage="Cancelado",updated=now(),progress=None);atomic_json(p,j);continue
            if j["state"] in ("running","verifying") and (j["attempt"]>=2 or j.get("snapshot",{}).get("style")=="automatic"):
                shutil.rmtree(output_dir(j["owner"],j["id"]),ignore_errors=True)
                j.update(state="failed",stage="Interrumpido",error="RETRY_LIMIT",updated=now(),progress=None);atomic_json(p,j);continue
            if j["state"] in ("queued","running","verifying"):
                path=p;j.update(state="running",stage="Preparando",attempt=j["attempt"]+1,updated=now(),progress=None)
                atomic_json(p,j);break
        if path is None:return False
    dest=output_dir(j["owner"],j["id"]);shutil.rmtree(dest,ignore_errors=True)
    started=time.monotonic();proc=None
    try:
        proc=subprocess.Popen([sys.executable,"-m","qaf_video.studio_api.lab","render",str(path)],
            start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        while proc.poll() is None:
            if read(path)["state"]=="cancel_requested" or time.monotonic()-started>MAX_SECONDS:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=8)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                raise RuntimeError("STOPPED")
            time.sleep(1)
        if proc.returncode!=0:raise RuntimeError("RENDER_FAILED")
        ev=read(dest/"evidence.json")
        fail(ev["technical"]["technical"]["technical_passed"] and sha256(dest/"video.mp4")==ev["technical"]["output_sha256"],"VERIFY_FAILED")
        with lock():
            state=read(path)["state"]
            if state=="cancel_requested":
                shutil.rmtree(dest,ignore_errors=True)
                state="cancelled";stage="Cancelado"
            else:state="ready_for_review";stage="Video listo para revisión"
            j=read(path);j.update(state=state,stage=stage,progress=None,updated=now(),wall_seconds=round(time.monotonic()-started,2));atomic_json(path,j)
    except Exception:
        shutil.rmtree(dest,ignore_errors=True)
        with lock():
            j=read(path);cancel=j["state"]=="cancel_requested"
            j.update(state="cancelled" if cancel else "failed",stage="Cancelado" if cancel else "Falló la generación",
                     error=None if cancel else "RENDER_OR_VERIFY_FAILED",progress=None,updated=now());atomic_json(path,j)
    finally:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=8)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    return True
def worker():
    def stop(signum,frame):raise SystemExit(143)
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    with lock("worker",nonblocking=True):
        while True:
            if not worker_once():time.sleep(2)
def json_result(data,status=200,headers=None):
    return status,"application/json; charset=utf-8",json.dumps(data,ensure_ascii=False,allow_nan=False).encode(),headers or []
def response(env,owner):
    path=env.get("PATH_INFO","");method=env.get("REQUEST_METHOD","GET")
    if method in ("POST","PATCH"):mutate(env,owner)
    if path=="/api/v1/session" and method=="GET":return json_result({"csrf":csrf(owner),"role":"private_lab_operator","scope":"private_lab","auth_mode":os.environ.get("CINEMA_AUTH_MODE","entra")})
    if path=="/api/v1/capabilities" and method=="GET":
        from .automatic_cinema import config
        try:
            d=config();auto={"configured":True,"max_shots":d["max_shots"],"format":d.get("format","horizontal")}
        except Exception:auto={"configured":False,"max_shots":0}
        return json_result({"automatic":auto,"research":True,"manual_assembly":True,"native_full_hd":False})
    if path=="/api/v1/models" and method=="GET":
        from .research_film import preflight as rp
        r=rp()
        return json_result({"registered_in_runtime":r["available"],"bundle":r,"catalog":[{"name":n,"status":"research_bundle_verified" if r["available"] else "research_only"} for n in ("Movimiento","Biomecánica","Contacto","Textil","Continuidad","Cámara","Voz","Música","Gráficos","Tipografía","Narrativa","Video neuronal")],"notice":"La evidencia de cada video distingue inferencia, comparación y referencia analítica. No se autoriza entrenamiento remoto todavía."})
    if path=="/api/v1/projects":
        if method=="GET":return json_result(records(owner,"projects"))
        if method=="POST":
            p=payload(body(env));p.update(id=uid(),revision=1,updated=now())
            with lock():
                fail(len(records(owner,"projects"))<MAX_PROJECTS,"PROJECT_QUOTA",409)
                atomic_json(record(owner,"projects",p["id"]),p)
            return json_result(p,201,[("ETag",'"1"')])
    m=re.fullmatch(r"/api/v1/projects/([0-9a-f]{32})(/preflight)?",path)
    if m:
        with lock():
            file,p=get(owner,"projects",m[1])
            if m[2] and method=="GET":return json_result(preflight(p,owner) if p["style"]=="cinematic" else preflight(p))
            if not m[2] and method=="GET":return json_result(p,headers=[("ETag",'"'+str(p["revision"])+'"')])
            if not m[2] and method=="PATCH":
                fail(env.get("HTTP_IF_MATCH")=='"'+str(p["revision"])+'"',"REVISION_CONFLICT",412)
                new=payload(body(env));new.update(id=p["id"],revision=p["revision"]+1,updated=now());atomic_json(file,new)
                return json_result(new,headers=[("ETag",'"'+str(new["revision"])+'"')])
    m=re.fullmatch(r"/api/v1/projects/([0-9a-f]{32})/reference/([0-5])",path)
    if m and method in ("GET","HEAD","POST"):
        from .cinematic_assembly import attach_reference,reference,reference_paths,MAX_IMAGE
        with lock():
            _,p=get(owner,"projects",m[1]);i=int(m[2])
            fail(p["style"]=="cinematic" and i<len(p["scenes"]),"INVALID_SCENE")
            if method in ("GET","HEAD"):
                fail(reference(owner_dir(owner),p,i) is not None,"NOT_FOUND",404)
                target,_=reference_paths(owner_dir(owner),p,i)
                return 200,"image/png",target.read_bytes(),[]
            fail(env.get("HTTP_IF_MATCH")=='"'+str(p["revision"])+'"',"REVISION_CONFLICT",412)
            fail(env.get("CONTENT_TYPE","").split(";")[0] in ("image/png","image/jpeg","image/webp","application/octet-stream"),"IMAGE_REQUIRED",415)
            fail(env.get("HTTP_X_CINEMA_RIGHTS")=="attested","MEDIA_RIGHTS_REQUIRED",409)
            try:n=int(env.get("CONTENT_LENGTH") or "0")
            except ValueError:raise APIError(400,"INVALID_LENGTH")
            fail(0<n<=MAX_IMAGE,"IMAGE_SIZE_LIMIT",413)
            fail(not any(read(q)["state"] in ("queued","running","verifying","cancel_requested") for q in root().glob("*/jobs/*.json")),"LAB_BUSY",409)
            try:r=attach_reference(owner_dir(owner),p,i,env["wsgi.input"],n)
            except Exception as e:raise APIError(422,"INVALID_REFERENCE_IMAGE") from e
            return json_result(r,201)
    m=re.fullmatch(r"/api/v1/projects/([0-9a-f]{32})/media/([0-5])",path)
    if m and method=="POST":
        from .cinematic_assembly import attach,MAX_CLIP
        fail(env.get("CONTENT_TYPE","").split(";")[0] in ("video/mp4","application/octet-stream"),"MP4_REQUIRED",415)
        fail(env.get("HTTP_X_CINEMA_RIGHTS")=="attested","MEDIA_RIGHTS_REQUIRED",409)
        try:n=int(env.get("CONTENT_LENGTH") or "0")
        except ValueError:raise APIError(400,"INVALID_LENGTH")
        fail(0<n<=MAX_CLIP,"CLIP_SIZE_LIMIT",413)
        with lock():
            _,p=get(owner,"projects",m[1])
            fail(env.get("HTTP_IF_MATCH")=='"'+str(p["revision"])+'"',"REVISION_CONFLICT",412)
            fail(p["style"]=="cinematic" and int(m[2])<len(p["scenes"]),"INVALID_SCENE")
            fail(not any(read(q)["state"] in ("queued","running","verifying","cancel_requested") for q in root().glob("*/jobs/*.json")),"LAB_BUSY",409)
            try:r=attach(owner_dir(owner),p,int(m[2]),env["wsgi.input"],n,env.get("HTTP_X_CINEMA_SOURCE"))
            except Exception as e:
                code=str(e)
                if code not in {"INVALID_SCENE","SOURCE_REQUIRED","CLIP_SIZE_LIMIT","MEDIA_QUOTA","SPACE_LIMIT","INCOMPLETE_UPLOAD","UNSUPPORTED_VIDEO","STILL_IMAGE","UNSUPPORTED_RESOLUTION","CLIP_TOO_SHORT_OR_LONG","NO_OBSERVED_MOTION"}:code="INVALID_VIDEO"
                raise APIError(422,code) from e
            return json_result(r,201)
    if path=="/api/v1/jobs":
        if method=="GET":return json_result([public_job(j) for j in records(owner,"jobs")])
        if method=="POST":
            j=queue(owner,body(env),env.get("HTTP_IDEMPOTENCY_KEY"))
            return json_result(public_job(j),202,[("Location","/api/v1/jobs/"+j["id"]),("Retry-After","3")])
    m=re.fullmatch(r"/api/v1/jobs/([0-9a-f]{32})(/cancel|/evidence|/video)?",path)
    if m:
        with lock():
            file,j=get(owner,"jobs",m[1])
            if not m[2] and method=="GET":return json_result(public_job(j),headers=[("Retry-After","3")])
            if m[2]=="/cancel" and method=="POST":
                if j["state"] in ("queued","running","verifying"):
                    j.update(state="cancel_requested",stage="Cancelación solicitada",updated=now());atomic_json(file,j)
                return json_result(public_job(j))
            if m[2] in ("/evidence","/video") and method in ("GET","HEAD"):
                fail(j["state"]=="ready_for_review","ASSET_NOT_READY",409)
                dest=output_dir(owner,j["id"])
                if m[2]=="/evidence":return json_result(read(dest/"evidence.json"))
                return media(env,dest/"video.mp4")
    raise APIError(404,"NOT_FOUND")
def media(env,p):
    size=p.stat().st_size;lo=0;hi=size-1;status=200
    r=env.get("HTTP_RANGE")
    if r:
        m=re.fullmatch(r"bytes=(\d*)-(\d*)",r)
        if not m or not (m[1] or m[2]):return 416,"video/mp4",b"",[("Content-Range",f"bytes */{size}")]
        if not m[1]:lo=max(0,size-int(m[2]))
        else:lo=int(m[1]);hi=min(hi,int(m[2])) if m[2] else hi
        if lo>hi or lo>=size:return 416,"video/mp4",b"",[("Content-Range",f"bytes */{size}")]
        status=206
    def stream():
        with p.open("rb") as f:
            f.seek(lo);remaining=hi-lo+1
            while remaining:
                b=f.read(min(65536,remaining))
                if not b:break
                remaining-=len(b);yield b
    headers=[("Accept-Ranges","bytes"),("Content-Length",str(hi-lo+1))]
    if status==206:headers.append(("Content-Range",f"bytes {lo}-{hi}/{size}"))
    return status,"video/mp4",b"" if env["REQUEST_METHOD"]=="HEAD" else stream(),headers
STATIC={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","application/javascript"),"/style.css":("style.css","text/css"),
 "/manifest.webmanifest":("manifest.webmanifest","application/manifest+json"),"/sw.js":("sw.js","application/javascript"),
 "/offline.html":("offline.html","text/html; charset=utf-8"),"/icons/icon-192.png":("icon-192.png","image/png"),
 "/icons/icon-512.png":("icon-512.png","image/png"),"/icons/maskable-512.png":("maskable-512.png","image/png"),"/icons/apple-180.png":("apple-180.png","image/png")}
def application(env,start):
    from http import HTTPStatus
    try:
        owner=principal(env)
        path=env.get("PATH_INFO","");method=env.get("REQUEST_METHOD")
        if path in STATIC and method in ("GET","HEAD"):
            name,mime=STATIC[path];data=(WEB/name).read_bytes()
            result=(200,mime,data,[])
        else:result=response(env,owner)
    except APIError as e:result=json_result({"error":e.code},e.status,[("WWW-Authenticate",'Basic realm="Cinema Lab privado", charset="UTF-8"')] if e.status==401 and os.environ.get("CINEMA_AUTH_MODE")=="lab_basic" else [])
    except Exception:result=json_result({"error":"INTERNAL_ERROR"},500)
    status,mime,data,headers=result
    headers+= [("Content-Type",mime),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Referrer-Policy","no-referrer"),
      ("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
      ("Strict-Transport-Security","max-age=31536000"),("X-Frame-Options","DENY")]
    if isinstance(data,bytes) and not any(k=="Content-Length" for k,v in headers):headers.append(("Content-Length",str(len(data))))
    start(f"{status} {HTTPStatus(status).phrase}",headers)
    if env.get("REQUEST_METHOD")=="HEAD":return [b""]
    return [data] if isinstance(data,bytes) else data

if __name__=="__main__":
    if sys.argv[1:]==["worker"]:worker()
    elif len(sys.argv)==3 and sys.argv[1]=="render":
        render_child(Path(sys.argv[2]))
    else:raise SystemExit("worker or render required")
