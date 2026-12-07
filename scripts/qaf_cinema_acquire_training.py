#!/usr/bin/env python3
"""Bounded, explicit acquisition; no scraping, no paid services, no automatic training clearance."""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,tempfile,time,zipfile
from pathlib import Path
from urllib.request import Request,urlopen,build_opener,HTTPRedirectHandler
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/"data/cinema_training/sources.json"
HOSTS={"dl.polyhaven.org","www.openslr.org","openslr.org","us.openslr.org","openslr.trmal.net","openslr.elda.org","openslr.magicdatatech.com","ambientcg.com","download.ambientcg.com","acg-download.struffelproductions.com","acg-downloads.struffelproductions.com"}
def check_url(url):
    u=urlsplit(url)
    if u.scheme!="https" or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):
        raise ValueError("Unexpected upstream host: "+str(u.hostname))
class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def hashes(p):
    sha=hashlib.sha256();md5=hashlib.md5()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):sha.update(b);md5.update(b)
    return sha.hexdigest(),md5.hexdigest()
def validate(p,row):
    size=p.stat().st_size
    if not 0<size<=row.get("max_bytes",row.get("bytes",0)):raise ValueError("size outside cap")
    if "bytes" in row and size!=row["bytes"]:raise ValueError("size mismatch")
    sha,md5=hashes(p)
    if row.get("md5") and md5!=row["md5"]:raise ValueError("upstream checksum mismatch")
    with p.open("rb") as f:head=f.read(4096)
    if b"<html" in head.lower() or b"<!doctype" in head.lower():raise ValueError("HTML instead of data")
    if row["file"].endswith(".hdr") and not head.startswith((b"#?RADIANCE",b"#?RGBE")):raise ValueError("not HDR")
    if row["file"].endswith(".zip"):
        with zipfile.ZipFile(p) as z:
            if not z.infolist():raise ValueError("empty ZIP")
            # No extraction: prevents traversal and decompression abuse.
            if any(x.file_size>2*1024**3 for x in z.infolist()):raise ValueError("unexpected archive member")
    if row["file"].endswith(".tsv") and b"\t" not in head:raise ValueError("not TSV")
    return dict(bytes=size,sha256=sha,md5=md5,upstream_checksum_verified=bool(row.get("md5")))
def download(row,dest):
    check_url(row["url"]);p=(dest/row["file"]).resolve()
    if not p.is_relative_to(dest):raise ValueError("path escape")
    p.parent.mkdir(parents=True,exist_ok=True)
    cap=row.get("max_bytes",row.get("bytes",0))
    if p.exists():
        return {**row,**validate(p,row),"state":"verified_existing"}
    if shutil.disk_usage(dest).free<cap+128*1024**2:raise ValueError("insufficient disk")
    fd,name=tempfile.mkstemp(dir=p.parent,prefix=".part-");os.close(fd);tmp=Path(name)
    try:
        req=Request(row["url"],headers={"User-Agent":"GoToGym-QAF-Cinema-Lab/3.0 (research acquisition; no bulk scraping)"})
        opener=build_opener(Redirect())
        with opener.open(req,timeout=60) as r,tmp.open("wb") as out:
            check_url(r.geturl())
            length=r.headers.get("Content-Length")
            if length and int(length)>cap:raise ValueError("server file exceeds cap")
            n=0;started=time.monotonic()
            for b in iter(lambda:r.read(1024*1024),b""):
                n+=len(b)
                if n>cap or time.monotonic()-started>900:raise ValueError("download budget exceeded")
                out.write(b)
        info=validate(tmp,row);os.replace(tmp,p)
        return {**row,**info,"state":"downloaded_verified","final_url":r.geturl()}
    finally:tmp.unlink(missing_ok=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dest",type=Path,default=ROOT/".cinema-data")
    ap.add_argument("--execute",action="store_true")
    ap.add_argument("--include-speech-audio",action="store_true",help="Optional ~801 MB CC BY-SA research-only archive; not commercial clearance")
    args=ap.parse_args();dest=args.dest.resolve();reg=json.loads(REG.read_text())
    rows=[r for r in reg["downloads"] if not r.get("optional") or args.include_speech_audio]
    if not args.execute:
        print(json.dumps({"mode":"plan_only","downloads":rows},indent=2));return
    dest.mkdir(parents=True,exist_ok=True);report=[]
    for row in rows:
        try:result=download(row,dest)
        except Exception as e:result={**row,"state":"failed","error":str(e)[:300]}
        report.append(result);print(row["id"],result["state"],result.get("bytes",0),flush=True)
    doc={"schema":"qaf_download_receipt_v1","commercial_training_approved":False,"rows":report}
    (dest/"receipt.json").write_text(json.dumps(doc,indent=2,ensure_ascii=False)+"\n")
    if any(r["state"]=="failed" for r in report):raise SystemExit(1)
if __name__=="__main__":main()
