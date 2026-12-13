import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from price import discounted


class Hidden(unittest.TestCase):
    def test_discount(self):
        self.assertEqual(discounted(1000, 10), 900)
        self.assertEqual(discounted(999, 15), 849)
        self.assertEqual(discounted(1000, 100), 0)
