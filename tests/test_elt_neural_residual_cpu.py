import unittest
from qaf_video.generative_research.elt_neural_residual_cpu import smoke,select

class ELTResidualTests(unittest.TestCase):
    def test_identity(self):
        smoke()
    def test_no_degradation(self):
        base={"mean_soft_iou":.6,"mean_mse":.1,"soft_iou_by_horizon":[.6]*4}
        worse={"mean_soft_iou":.65,"mean_mse":.09,"soft_iou_by_horizon":[.55,.65,.7,.7]}
        self.assertEqual(select({"quality_direct":base,"candidate":worse}),"quality_direct")
