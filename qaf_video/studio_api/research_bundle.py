"""Private, immutable research bundle. Never commit the bundle or expose it as static files."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
import numpy as np
from ..core import sha256,atomic_json
from ..generative_research.elt_m01_cpu import REV,SPLITS,valid_clip_path
from ..generative_research.elt_spatial_cpu import fk

MANIFEST="4c8efa81a42498a6abeb7420505b6ba1436c09b44dff3c2d63707b3e158aa3df"
FILES={
"motion_weights.npz":("outputs_multitrack_20261206-210928/motion_weights.npz","0d17a8d402f3aed4c70409df93221956174639b30e2300cdbd8d9c181eff8770"),
"motion_reversal.json":("outputs_multitrack_20261206-210928/motion_reversal.json","1448df8b73ed3d09111fbd9d05e1ce8efe72b548f4d93b5c6ed0bcbefd64c510"),
"motion_report.json":("outputs_multitrack_20261206-210928/report.json","597312704e93f2c0804682338a9bc6bd5f39c80b8b947fa2aad719dca6709d14"),
"spatial_weights.npz":("outputs_spatial_20261206-211517/spatial_weights.npz","f4014be57c9f45508605485f9fafc3c921b37e33c616511331b5064300482438"),
"quality_weights.npz":("outputs_quality_20261206-213547/quality_weights.npz","8cd7c2027e811709514bac4f084f20453fcae73622152264447ebacf99847b71"),
"membrane_weights.npz":("outputs_membrane_20261206-214714/membrane_weights.npz","64e630656dc19edf68e0b5059b86d7ff312a0fc524cce4f48fd49896928824b6"),
"camera_weights.npz":("outputs_camera_20261206-214208/camera_weights.npz","05170908a1f6a6c5fdc84e80e94343bd7cac090db66d2a4f757ea1cc35b0bd3f"),
"timing_weights.npz":("outputs_speech_20261206-212431/timing_weights.npz","a81e96924dc1c3fd77542e4a90b06131dcab8ea5e19f393c8c78aa6a6dec65b5"),
"mix_weights.npz":("outputs_music_mix_20261206-213208/mix_weights.npz","00859aee073a2203f1499d788cc3de1cd21ec56c2783f193970ae2e425822299"),
"editorial_weights.npz":("outputs_editorial_20261206-215143/editorial_weights.npz","4cd8b0c054af0356c8f21ec6885434763edd5b9399017ef11b14bac5ab362467"),
"typography_weights.npz":("outputs_typography_20261206-212032/typography_weights.npz","0db846e4a28b031c5b140d5c89de16deea3c41cb6d59fda1a0eb73b31660cd44"),
"raster_weights.npz":("outputs_neural_20261206-215723/raster_weights.npz","6feecb6f0e5641b460c6201868c1a94d2f05725a46d5eb4975e9ea75a5b7a7b1"),
"residual_weights.npz":("outputs_neural_residual_20261206-220119/residual_weights.npz","c321392a787147c652d8d29e2e92adfbb67a70c91d002b2c7ea5ae36eaa84f92"),
"residual_report.json":("outputs_neural_residual_20261206-220119/report.json","0495e96d98d935eb55cbf08e57943841e86f5003066c3bc08874ff7ba8006377")
}
def verified(p,h):
    if not p.is_file() or p.stat().st_size>30_000_000 or sha256(p)!=h:raise ValueError("Artifact missing or SHA mismatch: "+p.name)
    return p
def prepare(work,source,out):
    if out.exists():raise FileExistsError(out)
    mp=verified(work/"manifest_v3_clean_20261206-205439.json",MANIFEST)
    if subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True).strip()!=REV:raise ValueError("Corpus revision mismatch")
    m=json.loads(mp.read_text());chosen=None
    for row in m["splits"]["train"]:
        sid=int(row["subject"])
        if sid not in SPLITS["train"][:-4] or not valid_clip_path(row["path"],sid):continue
        p=(source/row["path"]).resolve()
        if not p.is_relative_to(source.resolve()):raise ValueError("Bad source path")
        verified(p,row["sha256"])
        q,names,_=fk(p.read_text())
        if len(q)>=210 and any("foot" in n.lower() or "toe" in n.lower() for n in names):
            chosen=(p,row);break
    if chosen is None:raise ValueError("No sufficiently long development motion")
    out.mkdir(mode=0o700,parents=True)
    for name,(rel,h) in FILES.items():shutil.copyfile(verified(work/rel,h),out/name)
    shutil.copyfile(mp,out/"development_manifest.json")
    shutil.copyfile(chosen[0],out/"motion.bvh")
    atomic_json(out/"source.json",{"path":chosen[1]["path"],"sha256":chosen[1]["sha256"],"subject":int(chosen[1]["subject"]),
      "revision":REV,"source":"CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu), NSF EIA-0196217",
      "scope":"private research only; no direct resale, actor release not verified"})
    verify(out)
    print("Verified",len(FILES),"artifacts and development BVH; private research bundle:",out)
def verify(root):
    for name,(_,h) in FILES.items():verified(root/name,h)
    m=json.loads(verified(root/"development_manifest.json",MANIFEST).read_text())
    s=json.loads((root/"source.json").read_text())
    if s["revision"]!=REV or s["subject"] not in SPLITS["train"][:-4] or not any(r["path"]==s["path"] and r["sha256"]==s["sha256"] and int(r["subject"])==s["subject"] for r in m["splits"]["train"]):raise ValueError("Unapproved motion source")
    verified(root/"motion.bvh",s["sha256"])
    return {"artifacts":{k:v[1] for k,v in FILES.items()},"source":s,"manifest_sha256":MANIFEST}
def array(root,name,key,shape):
    with np.load(root/name,allow_pickle=False) as z:a=z[key]
    if a.shape!=shape or not np.isfinite(a).all():raise ValueError("Invalid parameter "+key)
    return a
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",type=Path,required=True);p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();prepare(a.work,a.source,a.out)
