import json,shutil,tempfile,unittest
from pathlib import Path
import numpy as np
from PIL import Image
from qaf_video.presentation_adaptive import choose_cues,bed_envelope,fit_lines,voice_report,preview_presentation
from qaf_video.music_research.synthesis import write_wav
from qaf_video.core import sha256

class AdaptivePresentationTests(unittest.TestCase):
    def test_cue_grid_and_order(self):
        sr=1000;x=np.ones(6000)*.1;x[1800:2200]=0
        p=choose_cues(6,120,[2,3.5,5],x,sr)
        q=np.asarray(p["aligned_cues"])
        self.assertEqual(len(q),3);self.assertTrue((np.diff(q)>=.25).all())
        np.testing.assert_allclose(q*2,np.round(q*2))
    def test_masking_proxy(self):
        sr=1000;voice=np.r_[np.full(500,.05),np.zeros(1000),np.full(500,.05)]
        music=np.full(2000,.5);copy=voice.copy()
        env,r=bed_envelope(voice,music,sr)
        self.assertGreater(r["median_after_db"],r["median_before_db"])
        self.assertGreaterEqual(r["p10_after_db"],14-1e-8)
        self.assertGreater(env[1200],env[100])
        np.testing.assert_array_equal(voice,copy)
    def test_typography_fit_preserves_words(self):
        measure=lambda s,n:len(s)*n
        result=fit_lines("Una idea clara",measure,65,2,12,8)
        self.assertIsNotNone(result);size,lines=result
        self.assertEqual(" ".join(lines),"Una idea clara")
        self.assertTrue(all(measure(x,size)<=65 for x in lines))
        self.assertIsNone(fit_lines("Unapalabramuylarga",measure,20,2,12,8))
    def test_caption_audit_no_retiming(self):
        r=voice_report(np.ones(16000)*.1,16000,[{"text":"a"*30,"start":0,"end":1}])
        self.assertTrue(r["caption_flags"][0]["review"])
        self.assertFalse(r["voice_bytes_changed"])
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_real_preview_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"source";root.mkdir()
            Image.new("RGB",(32,32),(16,24,30)).save(root/"logo.png")
            font=Path(__file__).resolve().parents[1]/"qaf_video/assets/fonts/DejaVuSans.ttf"
            shutil.copy2(font,root/"font.ttf")
            t=np.arange(3*16000)/16000
            x=.15*np.sin(2*np.pi*220*t);x[16000:22000]*=.15
            write_wav(root/"voice.wav",np.column_stack([x,x]),16000)
            assets={n:dict(sha256=sha256(root/n),origin="synthetic test",rights="test only",privacy="private")
                    for n in ("logo.png","font.ttf","voice.wav")}
            m=dict(schema="qaf_cinema_project_v1",duration=3,fps=8,
                   shots=[dict(start=0,end=3,layout="outro")],logo="logo.png",
                   fonts={k:"font.ttf" for k in ("regular","bold","serif")},
                   voice="voice.wav",caption_audio_sha256=assets["voice.wav"]["sha256"],
                   assets=assets,subtitles=[],reviews={})
            p=root/"project.json";p.write_text(json.dumps(m));before=sha256(p)
            out=Path(tmp)/"review"
            result=preview_presentation(p,out)
            self.assertEqual(sha256(p),before)
            self.assertEqual(sha256(out/"voice.wav"),assets["voice.wav"]["sha256"])
            self.assertTrue((out/"preview.mp4").is_file())
            self.assertTrue(result["render"]["technical"]["technical_passed"])
            self.assertFalse(result["production_approved"])
            self.assertIsNotNone(result["music"]["adaptive_envelope"])
            with self.assertRaises(ValueError):preview_presentation(p,out)

if __name__=="__main__":unittest.main()
