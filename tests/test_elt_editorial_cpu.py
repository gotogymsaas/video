import unittest
from qaf_video.generative_research.elt_editorial_cpu import smoke

class ELTEditorialTests(unittest.TestCase):
    def test_graph_guard(self):
        smoke()
