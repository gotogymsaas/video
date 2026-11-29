import itertools,unittest
import numpy as np
from PIL import Image
from qaf_video.motion_graphics import schedule,chart_plan,accent_alpha,paint_accent,validate_plan

class MotionGraphicsTests(unittest.TestCase):
    def test_exact_vs_exhaustive(self):
        rng=np.random.default_rng(22)
        for _ in range(24):
            events=[dict(id=str(i),duration=3,cue=int(rng.integers(0,12)),
                         starts=list(range(10)),requires=["0"] if i==2 else [])
                    for i in range(3)]
            r=schedule(events,12,gap=1)
            candidates=[]
            for starts in itertools.product(range(10),repeat=3):
                if starts[2]<starts[0]+4:continue
                if any(b-a<4 for a,b in zip(sorted(starts),sorted(starts)[1:])):continue
                candidates.append(sum((s-e["cue"])**2 for s,e in zip(starts,events)))
            if candidates:self.assertEqual(r["cost"],min(candidates))
            else:self.assertEqual(r["status"],"abstain")
    def test_conflict_and_cycle(self):
        a=dict(id="a",duration=3,cue=0,starts=[0],requires=["b"])
        b=dict(id="b",duration=3,cue=3,starts=[3],requires=["a"])
        self.assertEqual(schedule([a,b],6)["status"],"abstain")
    def test_envelope_and_static(self):
        a=[accent_alpha(i,2,13) for i in range(15)]
        self.assertEqual(a[:3],[0.,0.,0.]);self.assertEqual(a[7],1.)
        self.assertEqual(a[12:], [0.,0.,0.])
        self.assertEqual(chart_plan([],15,{},reduced_motion=True)["status"],"static")
    def test_exact_sample_and_render(self):
        e=[dict(id="peak",sample_index=150,duration=9,cue=4,starts=[4])]
        p=chart_plan(e,24,{150:[.5,.4]});validate_plan(p,24)
        base=Image.new("RGBA",(200,200),(10,20,30,255))
        inactive=paint_accent(base.copy(),p,0,(20,20),(160,120))
        active=paint_accent(base.copy(),p,8,(20,20),(160,120))
        np.testing.assert_array_equal(np.asarray(inactive),np.asarray(base))
        self.assertGreater(np.count_nonzero(np.asarray(active)!=np.asarray(base)),0)
        self.assertEqual(active.getpixel((100,68)),base.getpixel((100,68)))
        with self.assertRaises(ValueError):chart_plan(e,24,{})
        with self.assertRaises(ValueError):validate_plan(p,23)

    def test_retime_existing_vfx(self):
        from qaf_video.motion_graphics import retime_vfx
        original={"purpose":"conceptual","events":[dict(type="pulse",center=[.4,.4],start=0.,end=.3),
            dict(type="link",points=[[.2,.2],[.7,.7]],start=.2,end=.8)]}
        options=[dict(id="a",event_index=0,cue=4,starts=[4],duration=6),
                 dict(id="b",event_index=1,cue=12,starts=[12],duration=6,requires=["a"])]
        new,plan=retime_vfx(original,options,24,gap=2)
        self.assertEqual(plan["events"][1]["start"],12)
        self.assertEqual(new["events"][1]["points"],original["events"][1]["points"])
        self.assertEqual(new["events"][0]["start"],4/24)
        self.assertEqual(original["events"][0]["start"],0.)
        self.assertEqual(retime_vfx(original,[],24,reduced_motion=True)[0]["events"],[])

if __name__=="__main__":unittest.main()
