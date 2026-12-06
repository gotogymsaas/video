import unittest
from qaf_video.generative_research.elt_neural_raster_cpu import smoke

class ELTNeuralRasterTests(unittest.TestCase):
    def test_neural_raster(self):
        smoke()
