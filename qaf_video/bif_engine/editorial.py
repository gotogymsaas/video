"""Opt-in preview integration with the existing canonical projects (C08/C10).
Never replaces original project or marks a human review approved.
"""
import copy, json, tempfile
from pathlib import Path
import numpy as np
from .components import plan_chain
from .pipeline import digest, write_json

def plan_project(project, specification):
    from ..core import validate
    from ..cinema_project import validate_cinema
    p=Path(project).resolve();m=json.loads(p.read_text(encoding="utf8"))
    spec=json.loads(Path(specification).read_text(encoding="utf8"))
    if spec.get("schema")!="qaf_bif_editorial_plan_v1" or spec.get("project_sha256")!=digest(p):
        raise ValueError("plan specification must bind current project")
    cinema=m.get("schema")=="qaf_cinema_project_v1"
    verifier=validate_cinema if cinema else validate
    verifier(m,p.parent,final=False)
    shots=m["shots"];options=spec["alternatives"]
    if len(options)!=len(shots) or not options or not 1<=len(options[0])<=8:
        raise ValueError("one alternatives group per shot")
    M=len(options[0])
    if any(len(g)!=M for g in options):raise ValueError("uniform option count required")
    for g in options:
        for a in g:
            z=a["zoom"]
            if len(z)!=2 or not all(np.isfinite(v) and 1<=v<=(1.7 if cinema else 1.3) for v in z):
                raise ValueError("invalid editorial zoom")
            if not isinstance(a["cost"],int) or isinstance(a["cost"],bool) or a["cost"]<0:
                raise ValueError("integer cost required")
    unary=[[a["loss"] for a in g] for g in options]
    costs=np.asarray([[a["cost"] for a in g] for g in options],int)
    pair=np.asarray(spec["pairwise"],float).reshape(len(shots)-1,M,M)
    result=plan_chain(unary,pair,spec["budget"],costs)
    out=copy.deepcopy(m)
    for shot,g,idx in zip(out["shots"],options,result["path"]):shot["zoom"]=g[idx]["zoom"]
    out["reviews"]={**out.get("reviews",{}),
        "picture":{"approved":False,"reviewer":"","at":""},
        "brand":{"approved":False,"reviewer":"","at":""}}
    verifier(out,p.parent,final=False)
    report={"schema":"qaf_bif_editorial_preview_v1","source_sha256":spec["project_sha256"],
        "spec_sha256":digest(specification),"solver":"classical_exact_chain_dp",
        "scope":"zoom alternatives only; user-supplied proxy costs; no QAF advantage claim",
        "plan":result,"production_approved":False,"source_modified":False}
    return out,report

def preview(project,specification,output,profile="proxy"):
    from ..pipeline import render_project
    from ..cinema_pipeline import render_cinema
    p=Path(project).resolve();dest=Path(output).resolve()
    side=dest.with_suffix(".bif.json")
    if dest.suffix!=".mp4" or dest.exists() or side.exists():
        raise ValueError("new MP4 output required")
    dest.parent.mkdir(parents=True,exist_ok=True)
    m,report=plan_project(p,specification)
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix=".bif-preview-",suffix=".json",delete=False) as f:
        temp=Path(f.name)
    try:
        write_json(temp,m)
        if digest(p)!=report["source_sha256"]:raise ValueError("source project changed")
        with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".bif-render-") as tmp:
            media=Path(tmp)/"preview.mp4"
            render=(render_cinema if m["schema"]=="qaf_cinema_project_v1" else render_project)
            result=render(temp,media,profile=profile,final=False)
            if digest(p)!=report["source_sha256"]:raise ValueError("source project changed during render")
            report["render"]=result;report["output_sha256"]=digest(media)
            # Create destination without overwriting a concurrently-created file.
            import os
            os.link(media,dest)
            try:write_json(side,report)
            except Exception:dest.unlink(missing_ok=True);raise
    finally:temp.unlink(missing_ok=True)
    return report
