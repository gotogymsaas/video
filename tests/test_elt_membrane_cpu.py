import unittest
from qaf_video.generative_research.elt_membrane_cpu import smoke

class ELTMembraneTests(unittest.TestCase):
    def test_modal_equivalence(self):
        smoke()
