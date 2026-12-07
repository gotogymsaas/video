"""Automatic private cinema pilot using a reviewed, locally installed ComfyUI backend.

No cloud endpoint, paid API, arbitrary user workflow, weight download or diagram fallback.
A successful adapter invocation is not a photorealism, lip-sync or QAF superiority certificate.
"""
from __future__ import annotations
import copy, json, os, re, time, uuid, hashlib
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from ..core import require,atomic_json,digest
from ..generative_research import comfy_local as comfy
from . import cinematic_assembly as ca

SQUASH=[
("Preparación","Cancha reglamentaria de squash, jugador adulto con raqueta y pelota; mostrar posición de un pie apoyado dentro del cuadro de servicio sin tocar sus límites."),
("Ejecución","Plano lateral continuo: soltar o lanzar la pelota y golpearla antes de que toque otra cosa; pelota va directamente a la pared frontal entre la línea de servicio y la de fuera."),
("Recuperación","Plano amplio: salvo volea del rival, primer bote en el cuarto trasero opuesto sin tocar líneas; jugador recupera posición central. No representar un saque de tenis.")]
TECHNOLOGY=[
("Mundo y protagonista","Presentar el entorno y la persona descritos, con iluminación cinematográfica y movimiento de cámara motivado."),
("Tecnología en acción","Mostrar visualmente la tecnología solicitada mediante una acción concreta y objetos coherentes; no inventar resultados científicos, sensores o prestaciones no indicados."),
("Valor humano","Mantener la misma persona, entorno y vestuario; mostrar el resultado narrativo y cerrar con el mensaje solicitado sin sustituirlo por diapositivas.")]
TENNIS=[
("Preparación","Cancha de tenis y deportista adulto; plano general que muestre empuñadura, postura y pelota antes de la acción solicitada."),
("Ejecución","Plano lateral continuo del movimiento indicado por el usuario, raqueta y pelota visibles, anatomía y contacto coherentes."),
("Recuperación","Mostrar la trayectoria de la pelota y el retorno a una postura estable; mantener la geometría de la cancha.")]
RUNNING=[
("Preparación","Establecer corredor adulto, prendas, superficie y entorno descritos."),
("Movimiento","Seguimiento lateral continuo del corredor; conservar longitud de extremidades, contacto del pie, ritmo, balanceo y vestuario."),
("Cierre","Mantener identidad y dirección de carrera; cámara amplia que muestre continuidad espacial.")]
GENERIC=[
("Apertura","Establecer lugar, protagonista, acción y objetivo con plano general."),
("Acción","Mostrar la acción principal en un plano continuo, con movimiento corporal natural y objetos coherentes."),
("Cierre","Mostrar consecuencia de la acción y resolución visual, conservar identidad y lugar.")]
def plan(purpose,seconds):
    n=seconds//5
    if n not in (1,3,6):raise ValueError("AUTOMATIC_MAX_30_SECONDS")
    # Explicit time ranges take precedence; no arbitrary inference of missing details.
    blocks=re.split(r"(?m)^\s*(?:\d{1,2}:\d{2}\s*[–—-]\s*\d{1,2}:\d{2}|\d{1,2}\s*[–—-]\s*\d{1,2}\s*(?:segundos|s))\s*[:.]?\s*",purpose)
    explicit=[x.strip() for x in blocks[1:] if x.strip()]
    if len(explicit)==n:return [{"title":"Escena "+str(i+1),"body":x[:2000]} for i,x in enumerate(explicit)]
    # The learned seed router has not passed evaluation (62.5%); use narrow explicit cues.
    base=SQUASH if re.search(r"\bsquash\b",purpose,re.I) else TENNIS if re.search(r"\btenis\b",purpose,re.I) else RUNNING if re.search(r"\b(running|corriendo|correr|maratón)\b",purpose,re.I) else TECHNOLOGY if re.search(r"\b(tecnolog[ií]a|futurista|inteligencia artificial|QAF)\b",purpose,re.I) else GENERIC
    if n==1:base=[("Plano piloto"," ".join(x[1] for x in base))]
    elif n==6:base=[(base[i//2][0]+(" · detalle" if i%2 else ""),base[i//2][1]+(" Primer plano del detalle físico." if i%2 else "")) for i in range(6)]
    return [{"title":t,"body":(b+"\nPropósito original: "+purpose)[:2000]} for t,b in base[:n]]

def config():
    if os.environ.get("CINEMA_AUTO_ENABLED")!="1":raise ValueError("GENERATOR_NOT_CONFIGURED")
    path=Path(os.environ.get("CINEMA_AUTO_CONFIG","/home/cinema-private/automatic.json"))
    d=json.loads(path.read_text())
    require(d.get("schema")=="qaf_cinema_auto_local_v1" and d.get("operator_approved") is True,"GENERATOR_NOT_APPROVED")
    require(d.get("max_shots") in (1,3,6),"INVALID_SHOT_LIMIT")
    for kind in ("image","video"):
        w=d[kind]
        require(isinstance(w.get("workflow"),dict) and w["workflow"],"WORKFLOW_REQUIRED")
        require(isinstance(w.get("bindings"),dict),"BINDINGS_REQUIRED")
        require(all(isinstance(w.get(k),str) and w[k].strip() for k in ("model_id","license","review_reference")),"MODEL_REVIEW_REQUIRED")
        require(re.fullmatch(r"[a-f0-9]{64}",w.get("weights_sha256","")) is not None,"MODEL_HASH_REQUIRED")
        keys=("prompt","seed") if kind=="image" else ("prompt","seed","image")
        for k in keys:
            bind=w["bindings"][k]
            require(bind["input"] in w["workflow"][bind["node"]]["inputs"],"INVALID_BINDING")
    require(d["video"].get("model_family")=="LTX-2.5","UNSUPPORTED_VIDEO_FAMILY")
    require(d.get("fps") in (24,25,30),"UNSUPPORTED_FPS")
    require(type(d.get("frames")) is int and d["frames"]%8==1 and d["frames"]>=5*d["fps"],"VIDEO_DURATION_REQUIRED")
    d["server"]=comfy.loopback_url(d.get("server","http://127.0.0.1:8188"))
    return d
def readiness(p,tools,space):
    try:
        d=config()
        require(len(p["scenes"])<=d["max_shots"],"SHOT_BUDGET")
        require(p["format"]==d.get("format","horizontal"),"FORMAT_UNSUPPORTED")
        require(not re.search(r"\b(voz|habla|hablando|locución|narración|explica|explique|explicando|enséñame|enseñame|tutorial)\b",p["purpose"],re.I) or d.get("speech_output_reviewed") is True,"SPEECH_BACKEND_REQUIRED")
        require(isinstance(comfy._json_request(d["server"],"GET","/system_stats"),dict),"GENERATOR_OFFLINE")
        state="configured_local_backend_not_quality_certified"
        ok=True
    except Exception as e:
        state=str(e) if isinstance(e,ValueError) and re.fullmatch(r"[A-Z_]+",str(e)) else "GENERATOR_OFFLINE_OR_INVALID_CONFIG"
        ok=False
    return {"can_render":bool(ok and tools and space),"profile":"landscape-proxy" if p["format"]=="horizontal" else "proxy","fps":30,
        "scope":"automatic_local_neural_pilot","generator_status":state,"duration":p["duration"],"required_weights_supported":False,
        "methods":[{"name":"Director","status":"bounded_template_planner; not semantic LLM"},{"name":"Imagen y movimiento","status":state},
        {"name":"QAF weights","status":"not integrated into neural conditioning"}]}

def patch_image(w,prompt,seed):
    result=copy.deepcopy(w["workflow"])
    for k,v in (("prompt",prompt),("seed",seed)):
        b=w["bindings"][k];result[b["node"]]["inputs"][b["input"]]=v
    return result
def image_generate(d,prompt,seed,out,timeout=180):
    from PIL import Image
    base=d["server"];w=d["image"]
    response=comfy._json_request(base,"POST","/prompt",{"prompt":patch_image(w,prompt,seed),"client_id":uuid.uuid4().hex})
    pid=response.get("prompt_id")
    require(isinstance(pid,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}",pid) is not None,"INVALID_PROMPT_ID")
    end=time.monotonic()+timeout;history=None
    while time.monotonic()<end:
        result=comfy._json_request(base,"GET","/history/"+pid)
        if pid in result:history=result[pid];break
        time.sleep(2)
    require(history is not None and history.get("status",{}).get("status_str")=="success","IMAGE_GENERATION_FAILED")
    node=history["outputs"][w["output_node"]]
    entries=node["images"];require(len(entries)==1,"EXPECTED_ONE_IMAGE")
    f=entries[0];name=f["filename"];sub=f.get("subfolder","")
    require(isinstance(name,str) and "/" not in name and "\\" not in name and name.lower().endswith(".png"),"INVALID_IMAGE_OUTPUT")
    require(isinstance(sub,str) and ".." not in Path(sub).parts and f.get("type")=="output","INVALID_IMAGE_OUTPUT")
    q=urlencode({"filename":name,"subfolder":sub,"type":"output"})
    with urlopen(Request(base+"/view?"+q),timeout=30) as r:
        data=r.read(ca.MAX_IMAGE+1)
    require(0<len(data)<=ca.MAX_IMAGE,"IMAGE_SIZE_LIMIT")
    out.write_bytes(data)
    with Image.open(out) as im:
        require(im.format=="PNG" and im.width*im.height<=12_000_000,"INVALID_IMAGE")
        im.verify()
    return {"prompt_id":pid,"sha256":ca.hashfile(out),"model_id":w["model_id"],"declared_weights_sha256":w["weights_sha256"],"workflow_sha256":digest(w["workflow"])}

def produce(dest,p,progress):
    d=config()
    require(readiness(p,True,True)["can_render"],"GENERATOR_NOT_READY")
    scratch=dest/"generated";scratch.mkdir()
    # Temporary private assembly workspace: no need for operator uploads or fake user attestation.
    work=dest/"assembly-input";work.mkdir()
    project={**p,"style":"cinematic"}
    rows=[];reports=[]
    for i,scene in enumerate(p["scenes"]):
        seed=int(digest({"purpose":p["purpose"],"scene":i})[:8],16)
        prompt=(scene["body"]+"\nPhotorealistic continuous cinematic shot, natural motion, no slides or text overlays.").strip()
        picture=scratch/("image-%d.png"%i)
        image_report=image_generate(d,prompt,seed,picture)
        progress("Imagen generada %d/%d"%(i+1,len(p["scenes"])),.4*i/len(p["scenes"]))
        w=d["video"];approval=scratch/("review-%d.json"%i)
        atomic_json(approval,{"operator_config_review":w["review_reference"],"model_license":w["license"],"input_generated_by":image_report["model_id"],"operator_approved":True})
        clip=scratch/("clip-%d.mp4"%i)
        job={"schema":"qaf_comfy_i2v_job_v1","model_family":w["model_family"],"license_checked":True,"rights_checked":True,
             "review_document":approval.name,"image":picture.name,"workflow":w["workflow"],"bindings":w["bindings"],
             "prompt":prompt,"seed":seed,"frames":d["frames"],"fps":d["fps"]}
        report=comfy.run_job(job,scratch,server=d["server"],execute=True,timeout=240,output=clip)
        require(report.get("actual_neural_inference") is True,"NO_INFERENCE")
        with clip.open("rb") as fp:
            row=ca.attach(work,project,i,fp,clip.stat().st_size,"external_generated")
        # Explicitly distinguish preapproved operator configuration from per-file human review.
        if d.get("speech_output_reviewed") is True and re.search(r"\b(voz|habla|hablando|locución|narración|explica|explique|explicando|enséñame|enseñame|tutorial)\b",p["purpose"],re.I):require(row["media"]["audio_present"],"SPEECH_AUDIO_MISSING")
        rows.append(row);reports.append({"image":image_report,"video":report,"declared_model_id":w["model_id"],"declared_weights_sha256":w["weights_sha256"]})
        progress("Movimiento generado %d/%d"%(i+1,len(p["scenes"])),.4*(i+1)/len(p["scenes"]))
    ca.produce(dest,project,work,rows,lambda v:progress("Montaje y verificación",.4+.6*v))
    evidence=json.loads((dest/"evidence.json").read_text())
    evidence.update(scope="automatic_local_neural_pilot",generator_reports=reports,rights_basis="operator-approved model configuration; human output review pending",director="bounded templates",production_approved=False)
    evidence["methods"].update(picture="local neural image and image-to-video workflows",neural_image_generation=True,neural_video_generation=True,qaf_checkpoints_invoked=False,voice_synthesis=False,lip_sync_verified=False)
    atomic_json(dest/"evidence.json",evidence)
