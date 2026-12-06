"""SLR72 real-speech timing pilot, CPU only. No voice synthesis or cloning."""
import argparse, csv, hashlib, io, json, re, time, unicodedata, wave, zipfile
from pathlib import Path
import numpy as np

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()

def normalize(s):
    return " ".join(unicodedata.normalize("NFC",s).casefold().split())

def group(s):
    return re.sub(r"[\W_]+"," ",normalize(s)).strip()

def features(s):
    s=normalize(s);words=re.findall(r"\w+",s)
    n=len(s);w=len(words);v=sum(c in "aeiouáéíóúü" for c in s)
    pause=sum(s.count(c) for c in ",;:");end=sum(s.count(c) for c in ".!?¿¡")
    digits=sum(c.isdigit() for c in s)
    # Text only at inference; no audio-derived leakage.
    x=np.array([1,n/50,w/10,v/25,pause,end,digits/5],float)
    return np.r_[x,x[1]*x[4],x[2]*x[5],x[3]*x[6]]

def split(text):
    k=int(hashlib.sha256(group(text).encode()).hexdigest()[:8],16)%10
    return "train" if k<6 else "probe" if k<8 else "reserved"

def load(index,archive,cap):
    rows={}
    with index.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.reader(f,delimiter="\t"):
            if len(row)<2:continue
            key=Path(row[0].strip()).stem
            s=" ".join(row[1:]).strip()
            if key and s:rows[key]=s
    result={"train":[],"probe":[]};seen_text=set();seen_audio=set();skipped={}
    def skip(reason):skipped[reason]=skipped.get(reason,0)+1
    with zipfile.ZipFile(archive) as z:
        files=[i for i in z.infolist() if i.filename.lower().endswith(".wav")]
        files.sort(key=lambda i:hashlib.sha256(i.filename.encode()).hexdigest())
        for i in files:
            key=Path(i.filename).stem
            if key not in rows:skip("unmatched_index");continue
            s=rows[key];g=group(s);part=split(s)
            if not g or part=="reserved":continue # do not read held-out audio
            if g in seen_text or len(result[part])>=cap:continue
            if i.file_size>20_000_000:skip("oversize");continue
            raw=z.read(i);h=hashlib.sha256(raw).hexdigest()
            if h in seen_audio:skip("duplicate_audio");continue
            try:
                with wave.open(io.BytesIO(raw),"rb") as a:
                    rate=a.getframerate();n=a.getnframes()
                    if not rate or n/rate<.25 or n/rate>30:skip("duration");continue
                    duration=n/rate
            except (wave.Error,EOFError):skip("wave_format");continue
            result[part].append((features(s),duration,key,h))
            seen_text.add(g);seen_audio.add(h)
            if all(len(v)>=cap for v in result.values()):break
    if min(map(len,result.values()))<30:raise ValueError("insufficient matched recordings: "+str({k:len(v) for k,v in result.items()})+"; "+str(skipped))
    return result,skipped

def fit_eval(rows):
    x=np.array([r[0] for r in rows["train"]]);y=np.array([r[1] for r in rows["train"]])
    v=np.array([r[0] for r in rows["probe"]]);t=np.array([r[1] for r in rows["probe"]])
    models={};pred={}
    # Fixed, transparent comparisons; no final holdout evaluation.
    models["median_seconds"]=np.array([np.median(y)])
    pred["median_seconds"]=np.full(len(t),np.median(y))
    for name,cols in (("length_only",2),("text_context",7),("text_interactions",10)):
        a=x[:,:cols];b=v[:,:cols]
        w=np.linalg.solve(a.T@a+.1*np.eye(cols),a.T@y)
        models[name]=w;pred[name]=np.clip(b@w,.25,30)
    metrics={k:{"mae_seconds":float(np.mean(np.abs(p-t))),"bias_seconds":float(np.mean(p-t))} for k,p in pred.items()}
    return models,metrics

def smoke():
    rng=np.random.default_rng(22);data={}
    for part in ("train","probe"):
        rows=[]
        for n in range(1,61):
            s="Hola "*n+("!" if n%2 else "")
            x=features(s);y=1+2*x[1]+.2*x[5]+rng.normal(0,.01)
            rows.append((x,y,str(n),"synthetic"))
        data[part]=rows
    _,m=fit_eval(data)
    assert m["length_only"]["mae_seconds"]<m["median_seconds"]["mae_seconds"]
    assert split("Hola mundo!") == split("HOLA MUNDO.")
    print("speech timing smoke passed; no human recordings used")

def run(index,archive,out,cap):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    rows,skipped=load(index,archive,cap)
    models,metrics=fit_eval(rows)
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"timing_weights.npz",**models)
    # No original audio or transcript text published.
    (out/"development_manifest.json").write_text(json.dumps({k:[{"file_id":r[2],"audio_sha256":r[3]} for r in v] for k,v in rows.items()},indent=2))
    report=dict(experiment="SLR72-text-to-duration-CPU-v0.1",source="https://www.openslr.org/72",
        source_license="CC BY-SA 4.0 as listed by OpenSLR; downstream review required",
        index_sha256=sha(index),archive_sha256=sha(archive),samples={k:len(v) for k,v in rows.items()},
        split="normalized transcript hash; NOT speaker-disjoint",reserved_audio_read=False,
        speaker_identity_verified=False,metrics=metrics,selected_by_probe=min(metrics,key=lambda k:metrics[k]["mae_seconds"]),
        skipped=skipped,checkpoint_sha256=sha(out/"timing_weights.npz"),elapsed_seconds=time.perf_counter()-start,
        voice_synthesis_trained=False,phase_controller_used=False,same_information_classical_equivalent=True,
        scope="predict utterance duration from text; not expressive prosody or human quality")
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--index",type=Path);ap.add_argument("--archive",type=Path);ap.add_argument("--out",type=Path)
    ap.add_argument("--cap",type=int,default=200)
    a=ap.parse_args()
    if a.smoke:smoke()
    else:
        if not all((a.index,a.archive,a.out)) or not 30<=a.cap<=1000:ap.error("index, archive, out and cap 30..1000 required")
        run(a.index,a.archive,a.out,a.cap)
