import tempfile
import unittest
from pathlib import Path
import numpy as np
from qaf_video.generative_research import elt_m01_cpu as m

class TestELTM01(unittest.TestCase):
    def test_cmu_padded_paths(self):
        for path,sid in [("data/035/35_01.bvh",35),("data/007/07_01.bvh",7),("data/002/02_01.bvh",2)]:
            self.assertTrue(m.valid_clip_path(path,sid))
        for path,sid in [("data/035/36_01.bvh",35),("../data/035/35_01.bvh",35),("/data/035/35_01.bvh",35),("data/035/35_01.bvh",36)]:
            self.assertFalse(m.valid_clip_path(path,sid))
        self.assertFalse({78,122} & set(m.SPLITS["test"]))
        self.assertTrue({1,3} <= set(m.SPLITS["test"]))

    def test_coupled_update(self):
        m.smoke()

    def test_bvh_rotation_only(self):
        head = "HIERARCHY\nROOT Hip\n{\nOFFSET 0 0 0\nCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation\nEnd Site\n{\nOFFSET 0 1 0\n}\n}\nMOTION\nFrames: 80\nFrame Time: 0.008333333\n"
        motion = "\n".join("0 0 0 %s %s %s" % (i, i*2, i*3) for i in range(80))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.bvh"; p.write_text(head+motion)
            a,names=m.read_bvh(p)
            self.assertEqual(a.shape,(20,3))
            self.assertEqual(names[0],("Hip","Zrotation"))
            self.assertTrue(np.allclose(np.diff(a[:,0]),4))
            x,y=m.examples(a,names)
            self.assertEqual(x.shape[1],15)
            self.assertTrue(np.allclose(y[:,-1]*30,np.tile([16,32,48],len(y)//3)))

if __name__ == "__main__":
    unittest.main()
