"""M08 CPU: learn dialogue/music gain from real speech and original DSP beds.
Only earlier development recordings; no synthesis training or subjective labels."""
import argparse, hashlib, io, json, tempfile, time, wave, zipfile
from pathlib import Path
import numpy as np
from ..music_research.synthesis import render, PRESETS
from .elt_speech_timing_cpu import sha

SR=16000
BLOCK=1600
TARGET_RATIO=10**(-10/20)
ARCHIVE="03721aa7b6b7fe1dd309a0c545cbef4898fac99ed811f4e1769b2fc16bb7eb70"
def pcm(raw):
    with wave.open(io.BytesIO(raw),"rb") as w:
        if w.getsampwidth()!=2:raise ValueError("PCM16 required")
        rate=w.getframerate();channels=w.getnchannels()
        a=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").reshape(-1,channels).astype(float).mean(axis=1)/32768
    if rate!=SR:
        a=np.interp(np.arange(round(len(a)*SR/rate))*rate/SR,np.arange(len(a)),a)
    return a

def rms(a):
    return np.sqrt(np.mean(a[:len(a)//BLOCK*BLOCK].reshape(-1,BLOCK)**2,axis=1))

def design(v,m,rel):
    prev=np.r_[v[0],v[:-1]]
    x=np.column_stack([np.ones(len(v)),v,m,prev])
    if rel:x=np.column_stack([x,v/np.maximum(m,.003),v*m,np.abs(v-prev)])
    return x

def oracle(v,m):
    # Editorial proxy: active speech-to-bed RMS >=10 dB, cap bed gain at .18;
    # silence permits gain .18. Not a perceptual intelligibility certificate.
    return np.where(v>=.012,np.minimum(.18,TARGET_RATIO*v/np.maximum(m,1e-8)),.18)

def score(rows,predict):
    metrics=[]
    for v,m in rows:
        target=oracle(v,m)
        g=np.clip(predict(v,m),0,.18)
        active=v>=.012
        excess=np.maximum(g*m-TARGET_RATIO*v,0)
        metrics.append([np.mean(abs(g-target)),np.mean(excess[active]) if active.any() else 0.,
            np.mean((excess[active]>1e-8)) if active.any() else 0.,np.mean(abs(np.diff(g))) if len(g)>1 else 0.,np.mean(g)])
    return dict(zip(("gain_mae","active_excess_rms","active_violation_fraction","gain_variation","mean_gain"),np.mean(metrics,axis=0).tolist()))

def fit(rows,rel):
    # Equal clip weight, no probe fit.
    A=[];B=[]
    for v,m in rows:
        x=design(v,m,rel);y=oracle(v,m)
        A.append(x.T@x/len(x));B.append(x.T@y/len(x))
    a=np.mean(A,axis=0);b=np.mean(B,axis=0)
    return np.linalg.solve(a+1e-4*np.diag(np.maximum(np.diag(a),1e-6)),b)

def experiment(train,probe):
    weights={k:fit(train,r) for k,r in (("individual",False),("relational",True))}
    functions={"fixed_018":lambda v,m:np.full(len(v),.18),
               "fixed_009":lambda v,m:np.full(len(v),.09),
               "analytic_oracle":oracle,
               "individual":lambda v,m:design(v,m,False)@weights["individual"],
               "relational":lambda v,m:design(v,m,True)@weights["relational"]}
    # Hard guard preserves per-block proxy, but does not guarantee perceived quality.
    functions["relational_guarded"]=lambda v,m:np.minimum(np.clip(functions["relational"](v,m),0,.18),oracle(v,m))
    return weights,{k:score(probe,f) for k,f in functions.items()}

def run(archive,manifest,out):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    if sha(archive)!=ARCHIVE:raise ValueError("unexpected source archive hash")
    d=json.loads(manifest.read_text())
    if set(d)!={"train","probe"}:raise ValueError("development manifest required")
    seen=set()
    for part in d:
        if len(d[part])!=200:raise ValueError("expected previous 200/200 speech development manifest")
        for r in d[part]:
            if r["audio_sha256"] in seen:raise ValueError("duplicate speech content")
            seen.add(r["audio_sha256"])
    rows={}
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(archive) as z:
        # Fixed presets, original score. New seeds and held preset in probe.
        beds={}
        for preset in PRESETS:
            for seed in (22,23):
                folder=Path(tmp)/(preset+str(seed))
                render(folder,preset,seconds=30,sample_rate=SR,seed=seed)
                beds[preset,seed]=pcm((folder/"preview.wav").read_bytes())
        members={}
        for info in z.infolist():
            if info.filename.lower().endswith(".wav"):
                key=Path(info.filename).stem
                if key in members:raise ValueError("duplicate WAV stem")
                members[key]=info
        for part,cap in (("train",48),("probe",24)):
            rows[part]=[]
            for i,r in enumerate(d[part][:cap]):
                info=members[r["file_id"]]
                if info.file_size>20_000_000:raise ValueError("WAV too large")
                raw=z.read(info)
                if hashlib.sha256(raw).hexdigest()!=r["audio_sha256"]:raise ValueError("speech hash mismatch")
                a=pcm(raw)
                if len(a)<BLOCK or len(a)>30*SR:raise ValueError("unexpected speech duration")
                preset=("run_club","coastal_pulse")[i%2] if part=="train" else "future_stride"
                b=beds[preset,22 if part=="train" else 23][:len(a)]
                rows[part].append((rms(a),rms(b)))
    weights,metrics=experiment(rows["train"],rows["probe"])
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"mix_weights.npz",**weights)
    report=dict(experiment="ELT-M08-mix-policy-CPU-v0.1",archive_sha256=ARCHIVE,
        speech_manifest_sha256=sha(manifest),train_clips=48,probe_clips=24,
        train_blocks=sum(len(v) for v,_ in rows["train"]),probe_blocks=sum(len(v) for v,_ in rows["probe"]),
        probe_music_preset="future_stride",metrics=metrics,
        checkpoint_sha256=sha(out/"mix_weights.npz"),elapsed_seconds=time.perf_counter()-start,
        reserved_audio_read=False,speaker_identity_verified=False,neural_music_trained=False,
        phase_controller_used=False,same_information_classical_equivalent=True,
        scope="real voice RMS and original DSP music; analytical editorial proxy only",
        limitations=["no human listening labels","not final FFmpeg loudness validation","no speaker-disjoint split","no superiority claim over exact analytic controller"])
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

def smoke():
    rng=np.random.default_rng(22)
    def rows():
        return [(rng.uniform(0,.1,100),rng.uniform(.01,.2,100)) for _ in range(5)]
    w,m=experiment(rows(),rows())
    assert m["analytic_oracle"]["gain_mae"]==0
    assert m["relational_guarded"]["active_violation_fraction"]==0
    assert all(np.isfinite(x).all() for x in w.values())
    print("M08 numerical smoke passed; synthetic RMS only")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true")
    p.add_argument("--archive",type=Path);p.add_argument("--manifest",type=Path);p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.smoke:smoke()
    else:
        if not all((a.archive,a.manifest,a.out)):p.error("archive, manifest, out required")
        run(a.archive,a.manifest,a.out)
