"""Conservative screening of an existing M06 report, no additional data read."""
import argparse,json
from pathlib import Path

def gate(report):
    output={}
    for view,r in report["results"].items():
        cells=r["cells"];base=r["baseline_by_probe"];b=cells[base]["probe"]
        keys=("window_crop_fraction","future_joint_crop_fraction","editorial_loss")
        eligible=[k for k,v in cells.items() if all(v["probe"][i]<=b[i]+1e-12 for i in keys)]
        selected=min(eligible,key=lambda k:cells[k]["probe"]["editorial_loss"])
        a=cells[selected]["validation"];b=cells[base]["validation"]
        valid=all(a[i]<=b[i]+1e-12 for i in keys)
        output[view]={"baseline":base,"selected_by_probe":selected,"probe_feasible_count":len(eligible),
          "baseline_validation":{i:b[i] for i in keys},"selected_validation":{i:a[i] for i in keys},
          "development_gate_passed":valid,"learned_candidate":not selected.startswith("current_"),
          "production_approved":False}
    return {"experiment":"M06-posthoc-development-gate-v0.1","test_read":False,
            "scope":"new posthoc development rule; future independent validation required",
            "views":output}

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("report",type=Path);a.add_argument("--out",type=Path,required=True);v=a.parse_args()
    if v.out.exists():raise FileExistsError(v.out)
    r=gate(json.loads(v.report.read_text()))
    v.out.write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
