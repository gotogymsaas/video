import unittest
from qaf_video.generative_research.elt_camera_cpu import smoke

class ELTCameraTests(unittest.TestCase):
    def test_framing(self):
        smoke()
