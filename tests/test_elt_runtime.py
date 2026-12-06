import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from qaf_video.core import atomic_json,sha256,ValidationError
from qaf_video import elt_runtime as e
from qaf_video.pipeline import render_project

class ELTRuntimeTests(unittest.TestCase):
    def test_ordinary_and_unsupported(self):
        self.assertEqual(e.Runtime({"shots":[]},Path(".")).report()["tracks"]["M01"],"not_invoked")
        with self.assertRaises(ValidationError):
            e.Runtime({"shots":[],"elt_required":["M01"]},Path("."))

    def test_mp4_with_verified_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);m=p/"models";m.mkdir()
            np.savez(m/"motion_weights.npz",ridge9=np.ones((9,4))*.01)
            np.savez(m/"spatial_weights.npz",local=np.ones((13,3))*.001,contact_proxy=np.zeros((6,1)))
            atomic_json(m/"motion_reversal.json",{"kind":"reversal","cuts":[2/7],"bin_alpha":[.375,.125],"global_alpha":.25,"shrink":1.})
            hashes={k:sha256(m/k) for k in e.HASHES}
            header="""HIERARCHY
ROOT Hips
{
OFFSET 0 0 0
CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
JOINT LeftFoot
{
OFFSET 0 -2 0
CHANNELS 3 Zrotation Xrotation Yrotation
End Site
{
OFFSET 0 -1 0
}
}
}
MOTION
Frames: 240
Frame Time: 0.008333333
"""
            (p/"motion.bvh").write_text(header+"\n".join("0 0 0 %.4f 0 0 0 0 0"%(i*.5) for i in range(240)))
            project={"schema":"qaf_video_project_v1","mode":"conceptual","duration":.4,"fps":10,
                     "shots":[{"start":0,"end":.4,"kind":"elt_motion","asset":"motion.bvh"}],
                     "assets":{"motion.bvh":{"sha256":sha256(p/"motion.bvh"),"origin":"synthetic fixture","rights":"fixture","privacy":"private"}},
                     "elt_required":list(e.MOTION)}
            atomic_json(p/"project.json",project)
            with patch.object(e,"HASHES",hashes),patch.dict(os.environ,{"QAF_ELT_MODEL_DIR":str(m)}):
                r=render_project(p/"project.json",p/"preview.mp4")
                self.assertTrue(r["technical"]["technical_passed"])
                self.assertEqual(r["training_runtime"]["frames"],4)
                self.assertEqual(r["training_runtime"]["model_hashes"],hashes)
                self.assertTrue(all(r["training_runtime"]["tracks"][k]=="executed_development_proxy" for k in e.MOTION))
                self.assertTrue(render_project(p/"project.json",p/"preview.mp4")["cache_hit"])
                (m/"motion_reversal.json").write_text("{}")
                with self.assertRaises(ValidationError):
                    render_project(p/"project.json",p/"preview.mp4")
            with self.assertRaises(ValidationError):
                render_project(p/"project.json",p/"final.mp4",final=True)
