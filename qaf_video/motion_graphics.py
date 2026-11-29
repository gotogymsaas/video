"""C21: frame-discrete attention scheduling and evidence-preserving accents.

Reuses the existing minimum-jerk model. No inferred attention, no invented
data, no claim of human comprehension or quantum speedup.
"""
from __future__ import annotations
import math
from .mathematics import minimum_jerk

def schedule(events, frames, gap=0):
    """Exact bounded DP on (completed-event mask, finish frame).

    Each event declares id, duration (frames), cue (preferred start),
    starts (allowed start frames), requires (precedence), and optional weight.
    All events are mandatory. One accent at a time. Half-open intervals.
    """
    if type(frames) is not int or not 1<=frames<=36000 or type(gap) is not int or gap<0:
        raise ValueError("invalid timeline")
    if not isinstance(events,list) or not 1<=len(events)<=8:
        raise ValueError("reference planner supports 1-8 events")
    ids=[e["id"] for e in events]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        raise ValueError("invalid event IDs")
    index={k:i for i,k in enumerate(ids)}
    deps=[];options=[]
    for i,e in enumerate(events):
        d=e["duration"];cue=e["cue"];starts=e["starts"];weight=e.get("weight",1.)
        req=e.get("requires",[])
        if (type(d) is not int or d<1 or type(cue) is not int or not 0<=cue<frames
            or not isinstance(starts,list) or not 1<=len(starts)<=32
            or any(type(s) is not int or not 0<=s<=frames-d for s in starts)
            or not math.isfinite(weight) or weight<0
            or not isinstance(req,list) or any(k not in index or k==ids[i] for k in req)):
            raise ValueError("invalid event window")
        deps.append(sum(1<<index[k] for k in set(req)))
        options.append([(s,s+d,float(weight)*(s-cue)**2) for s in sorted(set(starts))])
    full=(1<<len(ids))-1
    dp={0:{-gap:(0.,[])}}
    for mask in range(full+1):
        for finish,(cost,path) in dp.get(mask,{}).items():
            for i in range(len(ids)):
                bit=1<<i
                if mask&bit or deps[i]&mask!=deps[i]:continue
                for start,end,loss in options[i]:
                    if start<finish+gap:continue
                    m=mask|bit;bucket=dp.setdefault(m,{})
                    candidate=(cost+loss,path+[dict(id=ids[i],start=start,end=end)])
                    if end not in bucket or candidate[0]<bucket[end][0]:
                        bucket[end]=candidate
    if not dp.get(full):
        return {"status":"abstain","reason":"no feasible ordered nonoverlapping schedule"}
    cost,path=min(dp[full].values(),key=lambda v:(v[0],[(p["start"],p["id"]) for p in v[1]]))
    return {"status":"planned","cost":cost,"events":path,
            "frames":frames,"gap":gap,"solver":"exact_discrete_dp"}

def accent_alpha(frame,start,end,ramp=6):
    """C2 continuous envelope evaluated on a frame grid; zero outside interval.
    The last active sample is zero; intervals shorter than 3 frames are invalid.
    """
    if end-start<3 or ramp<1:raise ValueError("accent too short")
    if not start<=frame<end:return 0.
    r=min(ramp,(end-start-1)/2)
    return float(minimum_jerk(min((frame-start)/r,(end-1-frame)/r)))

def chart_plan(events,frames,points,*,gap=0,reduced_motion=False):
    """Schedule accents on exact source sample coordinates (not new values).
    points maps integer original indices to graph-card normalized coordinates.
    """
    if type(reduced_motion) is not bool:raise ValueError("invalid accessibility flag")
    if reduced_motion:return {"status":"static","events":[],"frames":frames}
    for e in events:
        k=e.get("sample_index")
        if type(k) is not int or k not in points or e["duration"]<3:
            raise ValueError("accent must bind a retained source sample and last >=3 frames")
    result=schedule(events,frames,gap)
    if result["status"]!="planned":return result
    rows={e["id"]:e for e in events}
    for e in result["events"]:
        k=rows[e["id"]]["sample_index"];x,y=points[k]
        if not all(math.isfinite(v) and 0<=v<=1 for v in (x,y)):
            raise ValueError("invalid plotted position")
        e.update(sample_index=k,point=[float(x),float(y)])
    return result

def validate_plan(plan,frames):
    if not isinstance(plan,dict) or plan.get("frames")!=frames:
        raise ValueError("invalid motion plan frame count")
    status=plan.get("status");events=plan.get("events")
    if status not in ("planned","static") or not isinstance(events,list) or len(events)>8:
        raise ValueError("invalid motion plan")
    if status=="static" and events:raise ValueError("static plan has events")
    if status=="planned" and not events:raise ValueError("empty planned motion")
    end=0;ids=set()
    for e in events:
        a,z=e["start"],e["end"];p=e["point"];i=e["id"]
        if (not isinstance(i,str) or not i or i in ids or type(a) is not int or type(z) is not int
            or not end<=a<z<=frames or z-a<3 or not isinstance(p,list) or len(p)!=2
            or not all(math.isfinite(v) and 0<=v<=1 for v in p)
            or type(e["sample_index"]) is not int or e["sample_index"]<0):
            raise ValueError("invalid accent")
        ids.add(i);end=z
    return plan

def paint_accent(layer,plan,frame,origin,size):
    """Draw a local ring around an existing chart point. Static evidence is
    never cropped, erased, rescaled, or interpolated in time.
    """
    from PIL import Image,ImageDraw
    x0,y0=origin;w,h=size
    for e in plan["events"]:
        a=accent_alpha(frame,e["start"],e["end"])
        if a<=0:continue
        x=x0+e["point"][0]*w;y=y0+e["point"][1]*h
        radius=max(4,round(w*.018));stroke=max(1,round(w*.004))
        # Clip overlay to plot card; no outside text/caption intrusion.
        tile=Image.new("RGBA",(w,h));d=ImageDraw.Draw(tile)
        cx=x-x0;cy=y-y0
        d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),
                  outline=(212,180,106,round(255*a)),width=stroke)
        layer.alpha_composite(tile,(x0,y0))
    return layer

def retime_vfx(vfx,events,frames,*,gap=0,reduced_motion=False):
    """Reuse hybrid_vfx geometry and renderer; change only event timing.
    Explicitly conceptual effects, not physical measurements.
    """
    import copy
    from .generative_research.hybrid_vfx import validate_events
    if not isinstance(vfx,dict) or vfx.get("purpose")!="conceptual":
        raise ValueError("conceptual VFX required")
    original=validate_events(vfx.get("events"),1.)
    if type(reduced_motion) is not bool:raise ValueError("invalid accessibility flag")
    if reduced_motion:return {**copy.deepcopy(vfx),"events":[]},{"status":"static","events":[],"frames":frames}
    if not isinstance(events,list) or sorted(e.get("event_index",-1) for e in events)!=list(range(len(original))):
        raise ValueError("each existing effect must be explicitly scheduled")
    plan=schedule(events,frames,gap)
    if plan["status"]!="planned":raise ValueError(plan["reason"])
    rows={e["id"]:e["event_index"] for e in events}
    result=copy.deepcopy(vfx)
    result["events"]=[{**original[rows[e["id"]]],"start":e["start"]/frames,"end":e["end"]/frames} for e in plan["events"]]
    validate_events(result["events"],1.)
    return result,plan
