"""Matched media benchmark, private, no training or perceptual claims."""
import argparse,json,os,tempfile,time
from pathlib import Path
from .core import sha256,atomic_json
from .communication_pipeline import preview

def compare(project,spec,output,preset="run_club",profile="proxy",seed=22):
    p=Path(project).resolve();s=Path(spec).resolve();out=Path(output).resolve()
    if out.exists() or any((d/".git").exists() for d in (out,*out.parents)):
        raise ValueError("new private destination outside Git required")
    source,contract=sha256(p),sha256(s)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".matched-") as tmp:
        root=Path(tmp)/"comparison";root.mkdir()
        arms={}
        for label,treatment in (("A","control"),("B","adaptive")):
            start=time.perf_counter()
            report=preview(p,s,root/label,preset,profile,seed,treatment=treatment)
            m=json.loads((root/label/"project.json").read_text())
            render=report["render"]
            arms[label]={"treatment":treatment,"wall_seconds":time.perf_counter()-start,
                "voice_sha256":m["caption_audio_sha256"],"video_sha256":sha256(root/label/"preview.mp4"),
                "seconds":render["seconds"],"frames":render["frames"],"fps":render["fps"],
                "profile":render["profile"],"resolution":render["resolution"],"preset":report["music"]["preset"],
                "technical_passed":render["technical"]["technical_passed"],"audio_encoded":render["audio_encoded"],
                "chart_points":[{"retained":g["C18"]["retained_count"],"original":g["C18"]["original_count"],
                    "data_sha256":g["C18"]["data_sha256"],"max_sample_error":g["C18"]["max_sample_error"]}
                    for g in report["C17_C19"]]}
        a,b=arms["A"],arms["B"]
        keys=("voice_sha256","seconds","frames","fps","profile","resolution","preset")
        if any(a[k]!=b[k] for k in keys):raise ValueError("unmatched comparison")
        if [g["data_sha256"] for g in a["chart_points"]]!=[g["data_sha256"] for g in b["chart_points"]]:
            raise ValueError("unmatched evidence")
        if not all(v["technical_passed"] for v in arms.values()):raise ValueError("technical delivery failed")
        if sha256(p)!=source or sha256(s)!=contract:raise ValueError("source changed")
        result={"schema":"qaf_communication_matched_v1","source_sha256":source,"spec_sha256":contract,
            "seed":seed,"arms":arms,"matched":True,"scope":"same voice, evidence, typography, duration and preset; A legacy DSP, B adaptive DSP and graph tolerance; not a blind trial",
            "production_approved":False,"perceptual_advantage_demonstrated":False,
            "human_review_pending":True}
        atomic_json(root/"comparison.json",result)
        if out.exists():raise ValueError("destination appeared")
        os.rename(root,out)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path);p.add_argument("--spec",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--preset",default="coastal_pulse")
    p.add_argument("--profile",default="proxy");p.add_argument("--seed",type=int,default=22)
    a=p.parse_args();print(json.dumps(compare(a.project,a.spec,a.out,a.preset,a.profile,a.seed),indent=2))

if __name__=="__main__":main()
