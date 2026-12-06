import unittest
from qaf_video.generative_research.elt_quality_cpu import smoke

class ELTQualityTests(unittest.TestCase):
    def test_tree_and_multihorizon(self):
        smoke()
