"""Synthetic shape/layout regression; not verification of original weights."""
import json,tempfile,unittest
from pathlib import Path
import numpy as np
from qaf_video.studio_api import research_film as film

class ResearchFilmTests(unittest.TestCase):
    def test_compute_and_frames(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            header="""HIERARCHY
ROOT Hip
{
OFFSET 0 0 0
CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
JOINT Foot
{
OFFSET 0 -1 0
CHANNELS 3 Zrotation Xrotation Yrotation
End Site
{
OFFSET 0 -1 0
}
}
}
MOTION
Frames: 1000
Frame Time: 0.008333333
"""
            (p/"motion.bvh").write_text(header+"\n".join("0 0 0 %f 0 0 %f 0 0"%(5*np.sin(i/25),10*np.cos(i/30)) for i in range(1000)))
            np.savez(p/"motion_weights.npz",ridge9=np.zeros((9,4)),ridge15=np.zeros((15,4)))
            (p/"motion_reversal.json").write_text(json.dumps({"kind":"reversal","cuts":[0,.3],"bin_alpha":[.25,.375,.125],"global_alpha":.25,"shrink":1.}))
            (p/"motion_report.json").write_text(json.dumps({"real_motion":{"policies":{"reversal_joint":{"experts":["reversal","ridge9"]}}}}))
            np.savez(p/"spatial_weights.npz",local=np.zeros((13,3)),contact_proxy=np.zeros((6,1)))
            np.savez(p/"quality_weights.npz",**{"local_0.01_tree":np.zeros((4,4))})
            b=film.membrane.sine_basis(24,64)
            np.savez(p/"membrane_weights.npz",sine_64_basis=b,sine_64_operator=film.membrane.operator(b,24))
            np.savez(p/"camera_weights.npz",**{"oblique_horizontal_local_0.1":np.zeros((9,3))})
            np.savez(p/"timing_weights.npz",text_context=np.zeros(7))
            np.savez(p/"editorial_weights.npz",speech_context=np.zeros(7),graph=np.zeros(6))
            np.savez(p/"typography_weights.npz",relational=np.zeros(11))
            weights=[np.zeros((19,24)),np.zeros(24),np.zeros(24),np.array(0.)]
            np.savez(p/"raster_weights.npz",**{"quality_"+str(i):w for i,w in enumerate(weights)})
            np.savez(p/"residual_weights.npz",**{"quality_mlp22_"+str(i):w for i,w in enumerate(weights)})
            (p/"residual_report.json").write_text(json.dumps({"selected_by_probe":"quality_direct","validation":{"quality_direct":{}}}))
            c=film.compute(p,film.SCENES)
            self.assertEqual(list(c["ledger"]),film.TRACKS)
            self.assertTrue(c["ledger"]["M12"]["residual_inference_executed"])
            for i in range(6):self.assertEqual(film.frame(i*300+90,c,film.SCENES).size,(960,540))

    def test_speech_overflow_is_advisory_for_text_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            sw=np.zeros(7);sw[0]=12
            ew=np.zeros(7);ew[0]=15
            np.savez(p/"timing_weights.npz",text_context=sw)
            np.savez(p/"editorial_weights.npz",speech_context=ew)
            plan=film.timing_plan(p,film.SCENES)
            self.assertEqual(plan["estimates"],[12.]*6)
            self.assertTrue(all(s>17 for s in plan["slots"]))
            self.assertEqual(plan["onscreen_hold_seconds"],[10.]*6)
            self.assertEqual(plan["hold_capped"],[True]*6)
            self.assertEqual(plan["speech_slot_fits"],[False]*6)
            self.assertTrue(all(x>7 for x in plan["speech_excess_seconds"]))
            self.assertEqual(sum(plan["onscreen_hold_seconds"]),60.)

    def test_delivery_retries_audio_and_preserves_gate(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);out=p/"video.mp4"
            bad=({"technical_passed":True,"checks":{"decode":True}},{"input_i":"-14","input_tp":"0"},False)
            good=({"technical_passed":True,"checks":{"decode":True}},{"input_i":"-14","input_tp":"-1.1"},True)
            def mux(args,**kwargs):
                Path(args[-1]).write_bytes(b"fixture")
            with patch.object(film,"run",side_effect=mux) as r,patch.object(film,"assess_delivery",side_effect=[bad,good]):
                _,_,attempts=film.finalize_delivery(p,p/"picture.mp4",p/"mix.wav",out)
            self.assertEqual(len(attempts),2)
            self.assertIn("loudnorm=I=-14:TP=-2.5:LRA=11",r.call_args.args[0])
            self.assertTrue(out.is_file())
            self.assertTrue(json.loads((p/"delivery_diagnostics.json").read_text())["passed"])
    def test_delivery_failure_is_not_published(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);out=p/"video.mp4"
            bad=({"technical_passed":False,"checks":{"frames":False}},{"input_i":"-14","input_tp":"-1.1"},False)
            def mux(args,**kwargs):Path(args[-1]).write_bytes(b"fixture")
            with patch.object(film,"run",side_effect=mux),patch.object(film,"assess_delivery",return_value=bad):
                with self.assertRaisesRegex(ValueError,"Delivery failed"):
                    film.finalize_delivery(p,p/"picture.mp4",p/"mix.wav",out)
            self.assertFalse(out.exists())
            diag=json.loads((p/"delivery_diagnostics.json").read_text())
            self.assertFalse(diag["passed"])
            self.assertEqual(len(diag["attempts"]),3)
