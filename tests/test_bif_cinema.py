import itertools, json, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from qaf_video.bif_engine import components as c, tensor as t
from qaf_video.bif_engine.pipeline import fixture, export_fixture

class TestBIFCinema(unittest.TestCase):
    def test_c01_tensor_and_residual(self):
        rng=np.random.default_rng(4);h=rng.normal(0,.2,5);a=rng.uniform(-.4,.4,4);b=rng.uniform(-.4,.4,4)
        state,bound,_=t.evolve_tensor(h,a,b,.4,4,4)
        v=t.exact(h,a,b,.4)
        dense=state[0][0]
        for x in state[1:]:dense=np.tensordot(dense,x,axes=(-1,0))
        self.assertLessEqual(np.linalg.norm(v-dense.reshape(-1)),bound+1e-9)
        p,phase=t.features(state,0,5);pe,ce=t.exact_features(v,5,0,5)
        np.testing.assert_allclose(p,pe,atol=1e-3);np.testing.assert_allclose(phase,ce,atol=1e-3)
    def test_c01_tensor_only_and_qubo(self):
        h=np.zeros(24);a=np.zeros(23);b=np.zeros(23);base=[1.,.9,.8,.1,0.,-.1]
        with patch.object(t,"exact",side_effect=AssertionError("no dense")):
            d=t.decide(h,a,b,9,15,base,[0]*5,max_sites=6,backend="tensor")
        self.assertEqual(d["action"],[1,1,1,0,0,0])
        self.assertEqual(d["status"],"numerically_certified_within_chain_model")
        Q=np.array(d["qubo"]);xs=np.array(list(itertools.product([0,1],repeat=6)))
        cost=np.einsum("bi,ij,bj->b",xs,Q,xs)+d["offset"]
        self.assertEqual(xs[np.argmin(cost)].tolist(),d["action"])
    def test_c01_abstain(self):
        d=t.decide(np.zeros(12),np.ones(11),np.ones(11),3,9,np.zeros(6),np.ones(5),
                   max_sites=6,backend="exact")
        self.assertEqual(d["status"],"abstain")
    def test_c02_observe(self):
        d=c.observe(np.eye(3),np.eye(3),[1,1,1],[0,1,0],[1,1,1],1)
        self.assertEqual(d["selected"],[1]);self.assertAlmostEqual(d["variance_after"],.5)
    def test_c03_region(self):
        q=np.zeros((8,2,2));q[:,1,1]=1;q[3,1,0]=.4
        x,m=c.correct_motion(q,np.ones((8,2),bool),[[0,1]],[1],np.ones(8,bool),0,2,6)
        np.testing.assert_array_equal(x[:2],q[:2]);np.testing.assert_array_equal(x[6:],q[6:])
        self.assertLess(m["loss_after"],m["loss_before"])
    def test_c04_schur(self):
        A=np.diag([3.,3.,3.])+np.diag([-1.,-1.],1)+np.diag([-1.,-1.],-1);b=np.array([1.,2.,3.])
        x,m=c.cloth_step(A,b,[1],[0,2]);np.testing.assert_allclose(x,np.linalg.solve(A,b))
        self.assertLess(m["residual"],1e-12)
    def test_c05_alignment_memory(self):
        a=np.array([[0.,0.],[1.,0.],[0.,1.]])
        b=a@np.array([[0.,-1.],[1.,0.]])+[2.,3.]
        R,t0,err=c.align_anchors(a,b);np.testing.assert_allclose(a@R+t0,b,atol=1e-12)
        _,u,m=c.memory_basis([[0,0],[1,2],[2,4]])
        self.assertEqual(u.shape,(2,1));self.assertEqual(m["rank"],1)
        x,P=c.reduced_update([0],[[1]],[[1]],[[0]],[[1]],[[1]],[2])
        np.testing.assert_allclose(x,[1]);np.testing.assert_allclose(P,[[.5]])
    def test_c06_fail_closed(self):
        row=dict(id="x",kind="pose",cost=1.,risk=.1,predicted_loss=.2,cost_weight=.1,
                 verified_pair=True,rights_review_record="fixture",synthetic=True)
        self.assertEqual(c.select_control([row],2,.2)["status"],"abstain")
        self.assertEqual(c.select_control([row],2,.2,True)["status"],"planned_synthetic")
    def test_c07_rank(self):
        m=c.allocate_ranks([[(1,4,.5),(2,8,.2)],[(1,4,.5),(2,8,.1)]],12)
        self.assertEqual(m["ranks"],[1,2]);self.assertEqual(m["params"],12)
    def test_c08_dp_and_render_budget(self):
        U=np.array([[1.,0.],[1.,0.],[1.,0.]])
        J=np.zeros((2,2,2));J[:,1,1]=3
        d=c.plan_chain(U,J,2,np.tile([0,1],(3,1)))
        self.assertEqual(d["path"],[1,0,1]);self.assertEqual(d["cost"],1)
        m=c.allocate_samples([1,4,9],[1,1,1],[1,1,1],12)
        self.assertEqual(sum(m["samples"]),12);self.assertEqual(m["samples"],[2,4,6])
    def test_c09_roi(self):
        self.assertEqual(c.ancestors([2],{2:[1],1:[0],0:[]},3),{0,1,2})
        self.assertIsNone(c.ancestors([2],{2:[1],1:[0],0:[]},2))
        a=np.zeros((3,3,3));b=np.ones_like(a);m=np.zeros((3,3,1));m[1,1]=1
        x,report=c.compose_roi(a,b,m);self.assertEqual(x.sum(),3)
        self.assertEqual(report["outside_max_change"],0)
    def test_c10_certification(self):
        self.assertEqual(c.decide_intervals([.8,.1],[.9,.2],[1,1],True)["action"],0)
        self.assertEqual(c.decide_intervals([.4,.3],[.8,.7],[1,1],True)["status"],"refine_or_abstain")
        self.assertEqual(c.decide_intervals([.8,.1],[.9,.2],[1,1])["status"],"empirical_review")
    def test_integrated_report(self):
        report,pose=fixture(22,"tensor")
        self.assertEqual(len(report["stages"]),10)
        self.assertEqual(pose.shape,(32,3,2))
        self.assertFalse(report["stages"]["C10"]["production_approved"])
        self.assertEqual(report["stages"]["C09"]["outside_max_change"],0)
        self.assertEqual(report["stages"]["C01"]["status"],"numerically_certified_within_chain_model")
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_integrated_mp4(self):
        report,pose=fixture(22,"exact")
        with tempfile.TemporaryDirectory() as tmp:
            export_fixture(tmp,pose,report)
            self.assertTrue(Path(tmp,"fixture.mp4").is_file())
            self.assertTrue(report["fixture_video"]["decoded"])
            self.assertEqual(int(report["fixture_video"]["nb_read_frames"]),32)

    def test_project_plan_does_not_modify_source(self):
        from qaf_video.bif_engine.editorial import plan_project
        from qaf_video.bif_engine.pipeline import digest
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp,"project.json");s=Path(tmp,"spec.json")
            p.write_text(json.dumps(dict(schema="qaf_video_project_v1",fps=24,duration=1,
                mode="conceptual",shots=[dict(start=0,end=1,zoom=[1,1])],reviews={"picture":{"approved":True}})))
            before=digest(p)
            s.write_text(json.dumps(dict(schema="qaf_bif_editorial_plan_v1",project_sha256=before,
                alternatives=[[dict(zoom=[1,1],cost=0,loss=.5),dict(zoom=[1,1.08],cost=1,loss=.1)]],
                pairwise=[],budget=1)))
            new,report=plan_project(p,s)
            self.assertEqual(new["shots"][0]["zoom"],[1,1.08])
            self.assertFalse(new["reviews"]["picture"]["approved"])
            self.assertEqual(digest(p),before)
            self.assertFalse(report["source_modified"])
            p.write_text(p.read_text()+" ")
            with self.assertRaises(ValueError):plan_project(p,s)

if __name__=="__main__":unittest.main()
