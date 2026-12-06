"""Learn a font-size proposal from actual FreeType/Pillow glyph bounds; CPU only."""
import argparse, functools, hashlib, json, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, __version__ as pillow_version

WORDS="bienestar movimiento energía equilibrio concentración fuerza recuperación hábitos entrenamiento salud propósito coherencia inteligencia descanso respiración ritmo aprende avanza descubre transforma comprende observa practica mejora cada día tu vida cuerpo mente momento naturalidad precisión felicidad".split()
SIZES=np.arange(12,65,4)

@functools.lru_cache(maxsize=64)
def font(path,size):
    return ImageFont.truetype(path,int(size))

def layout(path,text,size,width,height):
    f=font(path,int(size));lines=[]
    for word in text.split():
        if lines and f.getlength(lines[-1]+" "+word)<=width:
            lines[-1]+=" "+word
        else:lines.append(word)
    if not lines:return False,"",(0,0,0,0)
    s="\n".join(lines);draw=ImageDraw.Draw(Image.new("L",(1,1)))
    box=draw.multiline_textbbox((0,0),s,font=f,spacing=4)
    return box[2]-box[0]<=width and box[3]-box[1]<=height,s,box

def features(text,w,h):
    n=len(text);words=text.split();longest=max(map(len,words))
    a=np.array([1,w/320,h/120,n/60,len(words)/10,longest/15],float)
    return np.r_[a,a[1]*a[2],a[1]*a[3],a[2]*a[4],a[1]/max(a[3],.01),a[2]/max(a[4],.01)]

def cases(path,n,seed,seen):
    rng=np.random.default_rng(seed);rows=[]
    while len(rows)<n:
        s=" ".join(rng.choice(WORDS,size=int(rng.integers(3,19))))
        if s in seen:continue
        seen.add(s);w=int(rng.integers(180,541));h=int(rng.integers(70,221))
        feasible=[int(k) for k in SIZES if layout(path,s,k,w,h)[0]]
        if feasible:rows.append((s,w,h,max(feasible)))
    return rows

def evaluate(path,rows,weights):
    proposed=[];certified=[];overflow=0;checks=[];refs=[]
    for s,w,h,y in rows:
        x=features(s,w,h)[:len(weights)];pred=float(x@weights)
        i=int(np.argmin(abs(SIZES-pred)));k=int(SIZES[i]);proposed.append(abs(k-y))
        ok=layout(path,s,k,w,h)[0];overflow+=not ok
        # Exact certification: inspect larger candidates in descending order;
        # if none fit, use proposal if feasible, otherwise descend below it.
        count=1;best=None
        for z in reversed(SIZES[i+1:]):
            count+=1
            if layout(path,s,int(z),w,h)[0]:best=int(z);break
        if best is None and ok:best=k
        if best is None:
            for z in reversed(SIZES[:i]):
                count+=1
                if layout(path,s,int(z),w,h)[0]:best=int(z);break
        certified.append(best==y);checks.append(count)
        refs.append(int(np.sum(SIZES>=y)))
    return dict(proposal_mae_px=float(np.mean(proposed)),proposal_overflow_rate=float(overflow/len(rows)),
        exact_certification_accuracy=float(np.mean(certified)),mean_layout_checks=float(np.mean(checks)),
        descending_exact_checks=float(np.mean(refs)))

def run(path,out):
    start=time.perf_counter()
    if out.exists():raise FileExistsError(out)
    seen=set();train=cases(path,120,22,seen);probe=cases(path,60,23,seen)
    X=np.stack([features(s,w,h) for s,w,h,_ in train]);y=np.array([r[3] for r in train])
    models={};metrics={}
    for name,n in (("individual",6),("relational",11)):
        a=X[:,:n];W=np.linalg.solve(a.T@a+.1*np.eye(n),a.T@y)
        models[name]=W;metrics[name]=evaluate(path,probe,W)
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"typography_weights.npz",**models)
    # Persist actual rendered examples with verified glyph bounds.
    for i,(s,w,h,k) in enumerate(probe[:6]):
        ok,lines,box=layout(path,s,k,w,h);assert ok
        image=Image.new("RGB",(w+32,h+32),"white")
        ImageDraw.Draw(image).multiline_text((16-box[0],16-box[1]),lines,font=font(path,k),fill="black",spacing=4)
        image.save(out/f"render_{i}.png")
    report=dict(experiment="ELT-typography-CPU-v0.1",font_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        pillow_version=pillow_version,train_cases=len(train),probe_cases=len(probe),metrics=metrics,
        selected_by_probe=min(metrics,key=lambda k:metrics[k]["proposal_mae_px"]),
        checkpoint_sha256=hashlib.sha256((out/"typography_weights.npz").read_bytes()).hexdigest(),
        elapsed_seconds=time.perf_counter()-start,scope="generated text and actual glyph bounds; no human readability labels",
        phase_controller_used=False,cinematic_model_trained=False,
        same_information_classical_equivalent=True)
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--font",required=True);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args();run(a.font,a.out)
