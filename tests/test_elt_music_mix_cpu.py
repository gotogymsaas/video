import unittest
from qaf_video.generative_research.elt_music_mix_cpu import smoke

class ELTMusicMixTests(unittest.TestCase):
    def test_numerical_policy(self):
        smoke()
