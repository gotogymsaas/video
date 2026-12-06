"""Repair the frozen CMU manifest without consulting any test performance."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from elt_m01_cpu import REV, SPLITS, valid_clip_path

def repair(source,root,dest):
    if dest.exists(): raise FileExistsError(dest)
    original=source.read_bytes()
    m=json.loads(original)
    if m["revision"]!=REV or subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("wrong revision")
    for split in ("train","validation","test"):
        ids=SPLITS[split] if split!="test" else [76,105,29,78,140,19,122,135]
        rows=m["splits"][split]
        if len(rows)!=4*len(ids) or any(sum(int(r["subject"])==sid for r in rows)!=4 for sid in ids):
            raise ValueError("unexpected original split")
        if not all(valid_clip_path(r["path"],int(r["subject"])) for r in rows):
            raise ValueError("invalid original paths")
    tree=subprocess.check_output(["git","-C",str(root),"ls-tree","-r",REV],text=True)
    blobs={}
    for line in tree.splitlines():
        header,path=line.split("\t",1)
        mode,kind,sha=header.split()
        if kind=="blob": blobs[path]=sha
    development={sha for path,sha in blobs.items() if any(valid_clip_path(path,sid) for sid in SPLITS["train"]+SPLITS["validation"])}
    old=m["splits"]["test"]
    excluded=[r for r in old if int(r["subject"]) in (78,122)]
    retained=[r for r in old if int(r["subject"]) not in (78,122)]
    collisions=[r["path"] for r in excluded if blobs[r["path"]] in development]
    if len(collisions)!=7: raise ValueError("unexpected duplicate evidence")
    used=development|{blobs[r["path"]] for r in retained}
    if any(blobs[r["path"]] in development for r in retained): raise ValueError("remaining test leakage")
    new=[]
    for sid in (1,3):
        paths=sorted(p for p in blobs if valid_clip_path(p,sid))[:4]
        if len(paths)!=4: raise ValueError("replacement incomplete")
        for p in paths:
            if blobs[p] in used: raise ValueError("replacement duplicate")
            used.add(blobs[p]);new.append(dict(subject=sid,path=p))
    subprocess.run(["git","-C",str(root),"sparse-checkout","add","--stdin"],input="".join("/"+r["path"]+"\n" for r in new),text=True,check=True)
    for r in new:
        p=(root/r["path"]).resolve()
        if not p.is_relative_to(root.resolve()): raise ValueError("unsafe path")
        if subprocess.check_output(["git","hash-object",str(p)],text=True).strip()!=blobs[r["path"]]:
            raise ValueError("replacement blob mismatch")
        r["sha256"]=hashlib.sha256(p.read_bytes()).hexdigest()
    m["splits"]["test"]=retained+new
    rows=[r for split in m["splits"].values() for r in split]
    if len(rows)!=136 or len({r["path"] for r in rows})!=136 or len({r["sha256"] for r in rows})!=136 or len({blobs[r["path"]] for r in rows})!=136:
        raise ValueError("duplicate remaining")
    m["repair"]={"source_manifest_sha256":hashlib.sha256(original).hexdigest(),"excluded_test_ids":[78,122],"replacement_test_ids":[1,3],"duplicate_paths":collisions,"selection":"ascending eligible IDs, four first paths, exact blob checks against all development IDs","test_metrics_consulted":False,"actor_identity_verified":False}
    with dest.open("x") as f: json.dump(m,f,indent=2)
    print(json.dumps(m["repair"],indent=2))
    print("136 unique paths and declared hashes; actor identity still requires review")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    repair(a.source,a.root,a.out)
