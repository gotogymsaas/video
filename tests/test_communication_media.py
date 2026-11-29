import json, shutil, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from qaf_video.communication_pipeline import make_score, measure_prosody, preview
from qaf_video.music_research.synthesis import render,write_wav
from qaf_video.core import sha256,probe
from qaf_video.cinema_project import validate_cinema

class CommunicationMediaTests(unittest.TestCase):
    def test_score_changes_real_stems(self):
        with tempfile.TemporaryDirectory() as d:
            project={"duration":6.,"shots":[{"start":0},{"start":3}]}
            cues=[1.,3.,5.];x=.1*np.ones(96000)
            score,report=make_score(project,"run_club",cues,x)
            a=render(Path(d)/"a",seconds=6.,sample_rate=16000,cues=cues)
            b=render(Path(d)/"b",seconds=6.,sample_rate=16000,cues=cues,score=score)
            self.assertNotEqual(a["outputs"]["harmony"]["sha256"],b["outputs"]["harmony"]["sha256"])
            self.assertEqual(b["communication_score"],score)
            self.assertEqual(len(report["C12"]["voicings"]),4)
    def test_prosody_missing_and_tone(self):
        sr=16000;t=np.arange(sr)/sr
        x=.15*np.sin(2*np.pi*180*t);x[6400:12800]=0
        r=measure_prosody(x)
        self.assertIsNone(r["f0_hz"][12])
        self.assertAlmostEqual(r["f0_hz"][0],180,delta=5)
        self.assertIsNone(r["guide_hz"][12])
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_full_media_with_candidate_and_chart(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"source";root.mkdir()
            Image.new("RGB",(32,32),"#101012").save(root/"logo.png")
            font=Path(__file__).resolve().parents[1]/"qaf_video/assets/fonts/DejaVuSans.ttf"
            shutil.copy2(font,root/"font.ttf")
            t=np.arange(6*16000)/16000
            for name,hz in [("voice.wav",180),("take.wav",185)]:
                x=.15*np.sin(2*np.pi*hz*t);x[16000:24000]=0
                write_wav(root/name,np.column_stack([x,x]),16000)
            x=np.linspace(0,6,301);y=np.sin(x);y[150]=2
            data=dict(x=x.tolist(),y=y.tolist(),x_label="Tiempo (s)",y_label="Valor (u)",
                      source="Fixture",title="Señal sintética",scope="Simulación",mandatory=[150])
            (root/"data.json").write_text(json.dumps(data))
            assets={n:dict(sha256=sha256(root/n),origin="synthetic test",rights="test only",privacy="private")
                    for n in ("logo.png","font.ttf","voice.wav","take.wav","data.json")}
            captions=[{"start":1.,"end":2.,"text":"Ejemplo"}]
            m=dict(schema="qaf_cinema_project_v1",duration=6,fps=8,
                   shots=[dict(start=0,end=6,layout="headline",title="Señal sintética",body="Simulación",claim_ids=["fixture"])],
                   logo="logo.png",fonts={k:"font.ttf" for k in ("regular","bold","serif")},
                   voice="voice.wav",caption_audio_sha256=assets["voice.wav"]["sha256"],
                   assets=assets,subtitles=captions,reviews={},claims={"fixture":dict(source="Fixture",scope="Simulación",
                   status="illustrative",evidence_asset="data.json")})
            p=root/"project.json";p.write_text(json.dumps(m));original=sha256(p)
            sp=root/"spec.json";spec=dict(schema="qaf_communication_media_v1",project_sha256=original,
                voice_candidates=[dict(asset=n,sha256=assets[n]["sha256"],subtitles=captions,
                    metrics=metrics,reviewed=True,text_verified=True,consent_record="synthetic fixture",reviewer="test")
                    for n,metrics in [("voice.wav",[.1,.3,.3]),("take.wav",[0,.1,.1])]],
                graphs=[dict(shot_index=0,data_asset="data.json",epsilon=.03,visual_budget=6,
                    optional_nodes=[dict(id="grid",utility=.2,cost=1,requires=["axes"])],
                    motion=dict(events=[dict(id="peak",sample_index=150,cue=16,duration=12,starts=[12,16,20])]))])
            sp.write_text(json.dumps(spec));out=Path(d)/"review"
            result=preview(p,sp,out)
            self.assertEqual(sha256(p),original)
            updated=json.loads((out/"project.json").read_text())
            self.assertEqual(updated["voice"],"take.wav")
            self.assertEqual(updated["caption_audio_sha256"],assets["take.wav"]["sha256"])
            self.assertEqual(sha256(out/"data.json"),assets["data.json"]["sha256"])
            self.assertTrue((out/updated["shots"][0]["communication_graph"]).is_file())
            self.assertEqual(result["C17_C19"][0]["C21"]["events"][0]["start"],16)
            self.assertEqual(updated["shots"][0]["communication_motion"]["events"][0]["sample_index"],150)
            from qaf_video.cinema import Film
            film=Film(updated,out,"proxy")
            active=film.frame(22/8)
            updated["shots"][0].pop("communication_motion")
            static=Film(updated,out,"proxy").frame(22/8)
            self.assertGreater(np.count_nonzero(np.asarray(active)!=np.asarray(static)),0)
            graph=result["C17_C19"][0]["C18"]
            self.assertIn(150,graph["indices"]);self.assertLessEqual(graph["max_sample_error"],.030000001)
            self.assertTrue(result["render"]["technical"]["technical_passed"])
            self.assertFalse(result["production_approved"])
            self.assertEqual(result["C20"]["status"],"abstain")
            self.assertTrue((out/"preview.mp4").stat().st_size>0)
            streams=probe(out/"preview.mp4")["streams"]
            self.assertEqual({s["codec_type"] for s in streams},{"video","audio"})
            with self.assertRaises(ValueError):validate_cinema(updated,out,True)
            with self.assertRaises(ValueError):preview(p,sp,out)
            from qaf_video.communication_benchmark import compare
            comparison=compare(p,sp,Path(d)/"matched",preset="run_club")
            self.assertTrue(comparison["matched"])
            self.assertFalse(comparison["perceptual_advantage_demonstrated"])
            self.assertEqual(comparison["arms"]["A"]["voice_sha256"],comparison["arms"]["B"]["voice_sha256"])
            self.assertLessEqual(comparison["arms"]["B"]["chart_points"][0]["retained"],
                                 comparison["arms"]["A"]["chart_points"][0]["retained"])
            self.assertTrue((Path(d)/"matched"/"A"/"preview.mp4").is_file())
            self.assertTrue((Path(d)/"matched"/"B"/"preview.mp4").is_file())
            spec["project_sha256"]="wrong";sp.write_text(json.dumps(spec))
            with self.assertRaises(ValueError):preview(p,sp,Path(d)/"bad")
            self.assertFalse((Path(d)/"bad").exists())

if __name__=="__main__":unittest.main()
