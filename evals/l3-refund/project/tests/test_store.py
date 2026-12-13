import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from store import Store


class T(unittest.TestCase):
    def test_add(self):
        s = Store()
        s.add("a", "kim", 500)
        self.assertEqual(s.orders["a"]["paid"], 500)
