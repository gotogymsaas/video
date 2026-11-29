import itertools, unittest
import numpy as np
from qaf_video import communication_research as c

class CommunicationResearchTests(unittest.TestCase):
    def test_c11_matches_bruteforce(self):
        rng=np.random.default_rng(7);U=rng.random((4,3));J=rng.random((3,3,3));F=np.ones((4,3),bool);F[2,1]=False
        result=c.plan_joint(U,J,F)
        vals=[sum(U[t,p[t]] for t in range(4))+sum(J[t,p[t],p[t+1]] for t in range(3))
              for p in itertools.product(range(3),repeat=4) if all(F[t,p[t]] for t in range(4))]
        self.assertAlmostEqual(result["cost"],min(vals))
        F[2]=False;self.assertEqual(c.plan_joint(U,J,F)["status"],"abstain")
    def test_c12_voice_leading(self):
        r=c.voice_leading([[[48,60,64],[48,64,60]],[[50,62,65],[53,65,69]]],[[0,-10],[0,0]])
        self.assertEqual(r["path"][0],0)
        self.assertEqual(r["voicings"][1],[50,62,65])
    def test_c13_motif_and_rank(self):
        a=c.motif_signature([60,64,67],[.5,.5,1]);b=c.motif_signature([65,69,72],[1,1,2])
        self.assertEqual(a,b)
        r=c.motif_memory([[0,0],[1,2],[2,4]],.01)
        self.assertEqual(r["rank"],1)
        self.assertLess(r["discarded_fraction"],1e-10)
    def test_c14_speech_context(self):
        a=c.energy_plan([1,1],[0,0],continuity=0)
        b=c.energy_plan([1,1],[1,1],continuity=0,mask_weight=2)
        self.assertLess(b["levels"][0],a["levels"][0])
    def test_c15_preserves_missing_and_reduces_curvature(self):
        v=np.array([120.,145.,120.,np.nan,130.,150.,130.])
        r=c.smooth_prosody(v,np.isfinite(v),2)
        self.assertTrue(np.isnan(r[3]))
        self.assertLess(abs(np.diff(r[:3],n=2)[0]),abs(np.diff(v[:3],n=2)[0]))
        np.testing.assert_allclose(r[:3],c.smooth_prosody(v[:3],[1,1,1],2))
    def test_c16_eligibility(self):
        a=[[[0.],[1.]],[[0.],[1.]]];f=[[[0.],[1.]],[[0.],[1.]]]
        self.assertEqual(c.voice_candidates(a,f,[[False,True],[True,True]],[1])["path"][0],1)
        self.assertEqual(c.voice_candidates(a,f,[[False,False],[True,True]],[1])["status"],"abstain")
    def test_c17_mandatory_dependency(self):
        nodes=[dict(id="source",utility=0,cost=1,requires=[]),dict(id="data",utility=4,cost=2,requires=["source"])]
        self.assertEqual(c.select_visual(nodes,3,["data"])["selected"],["source","data"])
        self.assertEqual(c.select_visual(nodes,2,["data"])["status"],"abstain")
    def test_c18_bound_and_peak(self):
        t=np.linspace(0,5,1001);y=np.sin(t);y[300]=4
        r=c.simplify_series(t,y,.02,mandatory=[333])
        self.assertIn(300,r["indices"]);self.assertIn(333,r["indices"])
        self.assertLessEqual(r["max_sample_error"],.0200000001)
        self.assertLess(r["retained_count"],len(t))
    def test_c19_typography_gates(self):
        measure=lambda s,n:len(s)*n*.55
        args=("Una idea clara",measure,300,90,3,36,24)
        self.assertEqual(c.typography_choice(*args,"#FFFFFF","#101012")["status"],"planned")
        self.assertEqual(c.typography_choice(*args,"#777777","#777777")["status"],"review")
    def test_c20_and_demo(self):
        r=c.review_gate([.8,.4],[.9,.6],[True,True],dict(rights=True,fidelity=True,accessibility=True),True)
        self.assertEqual(r["action"],0);self.assertFalse(r["production_approved"])
        self.assertEqual(c.review_gate([.8,.4],[.9,.6],[True,True],{})["status"],"abstain")
        d=c.demo_research()
        self.assertEqual(len(d["stages"]),10)
        self.assertFalse(d["perceptual_advantage_demonstrated"])

if __name__=="__main__":unittest.main()
