import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from price import discounted


class T(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(discounted(1000, 0), 1000)
