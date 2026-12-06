"""Local, private end-to-end acceptance of the trained motion checkpoints."""
import argparse,json,os,shutil
from pathlib import Path
from .core import atomic_json,sha256,require
from .elt_runtime import HASHES,MOTION,load_bundle
from .pipeline import render_project

def preview(artifact_root,bvh,out,seconds,rights_record):
    artifact_root=Path(artifact_root).resolve();bvh=Path(bvh).resolve();out=Path(out).resolve()
    require(not out.exists(),"Use a new private output directory")
    require(isinstance(rights_record,str) and bool(rights_record.strip()),"Supply an actual rights review record")
    require(bvh.is_file() and bvh.suffix.lower()==".bvh" and bvh.stat().st_size<=25_000_000,"Invalid BVH input")
    require(0<seconds<=30 and abs(seconds*30-round(seconds*30))<1e-6,"Duration must align to 30 FPS")
    sources={}
    for name,expected in HASHES.items():
        prefix="outputs_spatial_*" if name.startswith("spatial") else "outputs_multitrack_*"
        matches=[p for p in artifact_root.glob(prefix+"/"+name) if p.is_file() and p.stat().st_size<1_000_000 and sha256(p)==expected]
        require(matches,"Original verified checkpoint not found: "+name)
        sources[name]=matches[0]
    out.mkdir(parents=True,mode=0o700);models=out/"private_models";models.mkdir(mode=0o700)
    for name,p in sources.items():
        shutil.copyfile(p,models/name);(models/name).chmod(0o600)
    load_bundle(models)
    shutil.copyfile(bvh,out/"motion.bvh");(out/"motion.bvh").chmod(0o600)
    project={"schema":"qaf_video_project_v1","mode":"conceptual","fps":30,"duration":seconds,
        "label":"DIAGNÓSTICO ELT / NO VIDEO FOTORREALISTA",
        "shots":[{"start":0,"end":seconds,"kind":"elt_motion","asset":"motion.bvh","title":"Aprendizaje de movimiento"}],
        "assets":{"motion.bvh":{"sha256":sha256(out/"motion.bvh"),"origin":"operator-supplied BVH","rights":rights_record,"privacy":"private"}},
        "elt_required":list(MOTION)}
    atomic_json(out/"project.json",project)
    old=os.environ.get("QAF_ELT_MODEL_DIR")
    try:
        os.environ["QAF_ELT_MODEL_DIR"]=str(models)
        report=render_project(out/"project.json",out/"preview.mp4","proxy")
    finally:
        if old is None:os.environ.pop("QAF_ELT_MODEL_DIR",None)
        else:os.environ["QAF_ELT_MODEL_DIR"]=old
    require(report["technical"]["technical_passed"] and report["training_runtime"]["frames"]==round(seconds*30),"ELT acceptance failed")
    require(all(report["training_runtime"]["tracks"][k]=="executed_development_proxy" for k in MOTION),"ELT tracks were not executed")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact-root",type=Path,required=True);p.add_argument("--bvh",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--seconds",type=float,default=2)
    p.add_argument("--rights-record",required=True)
    a=p.parse_args()
    print(json.dumps(preview(a.artifact_root,a.bvh,a.out,a.seconds,a.rights_record),indent=2))
