#!/usr/bin/env python3
"""Reproduce the initial director seed classifier; research-only, not used in production."""
import argparse,json,math,re,unicodedata
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def tokens(s):
    s="".join(c for c in unicodedata.normalize("NFD",s) if unicodedata.category(c)!="Mn").lower()
    return re.findall("[a-z0-9]+",s)
def fit(rows):
    counts={};totals={};v=set()
    for row in rows:
        if row["split"]!="train":continue
        k=row["label"];counts.setdefault(k,Counter()).update(tokens(row["prompt"]))
    for k,c in counts.items():v.update(c);totals[k]=sum(c.values())
    return {"schema":"qaf_director_nb_v1","algorithm":"multinomial naive Bayes Laplace alpha=1; equal priors","classes":list(counts),"vocabulary":sorted(v),"counts":counts,"totals":totals,"threshold":.52,"minimum_known_tokens":1}
def predict(m,prompt):
    v=set(m["vocabulary"]);words=[w for w in tokens(prompt) if w in v]
    if not words:return "general"
    scores={k:sum(math.log((m["counts"][k].get(w,0)+1)/(m["totals"][k]+len(v))) for w in words) for k in m["classes"]}
    top=max(scores,key=scores.get);peak=scores[top]
    conf=1/sum(math.exp(s-peak) for s in scores.values())
    return top if conf>=m["threshold"] else "general"
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",type=Path,required=True);a=ap.parse_args()
    rows=json.loads((ROOT/"data/cinema_training/director_seed.json").read_text())
    m=fit(rows);test=[{**r,"prediction":predict(m,r["prompt"])} for r in rows if r["split"]=="test"]
    correct=sum(r["prediction"]==r["label"] for r in test)
    a.out.mkdir(parents=True,exist_ok=True)
    report={"train":sum(r["split"]=="train" for r in rows),"test":len(test),"correct":correct,"accuracy":correct/len(test),"predictions":test,"deployed":False,"scope":"authored seed routing only"}
    (a.out/"model.json").write_text(json.dumps(m,indent=2,ensure_ascii=False)+"\n")
    (a.out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
