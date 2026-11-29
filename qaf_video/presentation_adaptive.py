"""Adaptive presentation policy: temporal boundaries, audio masking proxy, type fit.

All scores are editorial proxies, not trained preference or QAF superiority.
The classical dynamic program receives the same information.
"""
import math
import numpy as np

def choose_cues(seconds,bpm,shot_starts,voice,sr=16000):
    """Three section cues aligned to the beat, cuts and low speech energy.
    No picture edit or voice timing changes. Global exact DP on beat grid.
    """
    if not 3<=seconds<=120 or not 60<=bpm<=200 or sr<=0:
        raise ValueError("invalid presentation timing")
    x=np.asarray(voice,float);cuts=np.asarray(shot_starts,float)
    if x.ndim!=1 or not x.size or not np.isfinite(x).all() or not np.isfinite(cuts).all():
        raise ValueError("invalid voice/cuts")
    grid=np.arange(60/bpm,seconds,60/bpm)
    if len(grid)<3:raise ValueError("not enough beats")
    radius=round(.12*sr)
    def rms(t):
        i=round(t*sr);v=x[max(0,i-radius):min(len(x),i+radius)]
        return float(np.sqrt(np.mean(v*v))) if len(v) else 0.
    energies=np.array([rms(t) for t in grid])
    scale=max(float(np.sqrt(np.mean(x*x))),1e-8)
    activity=np.minimum(energies/scale,3)
    distance=np.min(abs(grid[:,None]-cuts[None,:]),axis=1) if len(cuts) else np.zeros(len(grid))
    targets=seconds*np.array([.22,.48,.83])
    costs=((grid[None,:]-targets[:,None])/seconds)**2+.015*activity[None,:]+.02*np.minimum(distance[None,:]/(60/bpm),3)
    dp=costs[0].copy();parents=[]
    for row in costs[1:]:
        v=dp[:,None]+row[None,:];v[grid[None,:]-grid[:,None]<.25]=np.inf
        p=np.argmin(v,axis=0);dp=v[p,np.arange(len(grid))];parents.append(p)
    i=int(np.argmin(dp))
    if not np.isfinite(dp[i]):raise ValueError("no feasible musical section sequence")
    loss=float(dp[i]);ids=[i]
    for p in reversed(parents):i=int(p[i]);ids.append(i)
    idx=ids[::-1]
    return {"aligned_cues":grid[idx].tolist(),"targets":targets.tolist(),"objective":loss,
            "speech_energy_proxy":activity[idx].tolist(),"distance_to_cut_seconds":distance[idx].tolist(),
            "solver":"exact classical beat-grid DP","bpm":bpm,"phase_seconds":0.,
            "scope":"cue timing only; no listener preference claim"}

def voice_report(voice,sr,captions):
    from .voice_rhythm import silence_metrics
    x=np.asarray(voice,float)
    r=silence_metrics(x,sr)
    rows=[]
    for cue in captions:
        dt=cue["end"]-cue["start"]
        if dt<=0:raise ValueError("invalid caption")
        cps=len(cue["text"])/dt
        rows.append({"start":cue["start"],"end":cue["end"],"cps":float(cps),"review":cps>20})
    return {**r,"caption_flags":rows,"voice_bytes_changed":False,
            "naturalness_certified":False,"next_step":"listen; re-ASR required after any voice retiming"}

def bed_envelope(voice,music,sr,margin_db=14.,frame_seconds=.1,base_gain=.24):
    """Attenuate music only in active speech windows; keep timing and pitch.
    Window RMS is not a measure of word recognition. Attack/release smoothing
    is conservative only as a proxy; FFmpeg sidechain remains downstream.
    """
    v=np.asarray(voice,float);m=np.asarray(music,float)
    if (v.ndim!=1 or m.ndim!=1 or not v.size or not m.size
        or not np.isfinite(v).all() or not np.isfinite(m).all()
        or not 0<base_gain<=1 or not 0<=margin_db<=40 or sr<=0 or not .02<=frame_seconds<=1):
        raise ValueError("invalid audio analysis")
    n=len(m);block=max(1,round(sr*frame_seconds));padded=np.zeros(n)
    padded[:min(n,len(v))]=v[:n]
    starts=np.arange(0,n,block);target=[];active=[];raw_margin=[]
    floor=max(10**(-42/20),.05*np.sqrt(np.mean(v*v)))
    for i in starts:
        s=padded[i:i+block];b=m[i:i+block]
        vr=float(np.sqrt(np.mean(s*s)));mr=float(np.sqrt(np.mean(b*b)))
        on=vr>=floor;active.append(on)
        raw_margin.append(20*math.log10(max(vr,1e-8)/max(base_gain*mr,1e-8)))
        target.append(min(base_gain,vr*10**(-margin_db/20)/max(mr,1e-8)) if on else base_gain)
    # Look ahead one block for attack; release over ~0.4 s.
    target=np.array(target);ahead=np.minimum(target,np.r_[target[1:],target[-1]])
    gain=ahead.copy();release=math.exp(-frame_seconds/.4)
    for i in range(1,len(gain)):
        if gain[i]>gain[i-1]:gain[i]=release*gain[i-1]+(1-release)*gain[i]
    # Piecewise interpolation is kept below the per-block target in active windows.
    env=np.interp(np.arange(n),starts,gain)
    for j,i in enumerate(starts):
        if active[j]:env[i:i+block]=np.minimum(env[i:i+block],target[j])
    after=[]
    for j,i in enumerate(starts):
        if active[j]:
            vr=np.sqrt(np.mean(padded[i:i+block]**2));mr=np.sqrt(np.mean((m[i:i+block]*env[i:i+block])**2))
            after.append(float(20*np.log10(max(vr,1e-8)/max(mr,1e-8))))
    before=np.asarray(raw_margin)[np.asarray(active,bool)]
    report={"active_windows":len(after),"window_seconds":frame_seconds,
            "target_margin_db":margin_db,"base_gain":base_gain,
            "median_before_db":float(np.median(before)) if len(before) else None,
            "median_after_db":float(np.median(after)) if after else None,
            "p10_after_db":float(np.percentile(after,10)) if after else None,
            "min_gain":float(env.min()),"max_gain":float(env.max()),
            "scope":"pre-mix mono RMS proxy; not perceptual intelligibility"}
    return env,report

def adapt_bed(music,voice,output,sr=48000):
    """Apply measured envelope to stereo music; no alteration of narration."""
    import wave
    from .voice_lab import decode
    with wave.open(str(music),"rb") as f:
        if f.getframerate()!=sr or f.getnchannels()!=2 or f.getsampwidth()!=2:
            raise ValueError("adaptive bed expects stereo 16-bit DSP WAV")
        a=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").reshape(-1,2).astype(float)/32768
    v=decode(voice,sr)
    # Use stereo RMS magnitude (opposite-phase stereo must not cancel).
    m=np.sqrt(np.mean(a*a,axis=1))
    env,report=bed_envelope(v,m,sr)
    from .music_research.synthesis import write_wav
    write_wav(output,a*env[:,None],sr)
    return report

def fit_lines(text,measure,width,max_lines,preferred,min_size):
    """Largest permitted font with exact words, explicit line breaks and safe width.
    Returns None if content cannot fit without violating the readability floor.
    """
    if not isinstance(text,str) or not 1<=min_size<=preferred or width<=0 or max_lines<1:
        raise ValueError("invalid typography request")
    for size in range(preferred,min_size-1,-1):
        lines=[];valid=True
        for para in text.split("\n"):
            line=""
            for word in para.split(" "):
                candidate=word if not line else line+" "+word
                if measure(candidate,size)>width and line:
                    lines.append(line);line=word
                else:line=candidate
                if measure(line,size)>width:valid=False;break
            if not valid:break
            lines.append(line)
        if valid and len(lines)<=max_lines:return size,lines
    return None
