import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checkout import summary


class Hidden(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(summary([(1005, 1)], " save10 ")["discount"], 101)
        self.assertEqual(summary([(2999, 1)], "FLAT500")["discount"], 0)
        self.assertEqual(summary([(3000, 1)], "flat500")["discount"], 500)
        self.assertEqual(summary([(50000, 1)])["shipping"], 0)
        self.assertEqual(summary([(50000, 1)], "SAVE10")["shipping"], 3000)
        self.assertEqual(summary([(80000, 1)], None, "JEJU")["shipping"], 0)
        self.assertEqual(summary([(79999, 1)], "", "JEJU")["shipping"], 6000)
        self.assertEqual(summary([])["total"], 0)
        for items, code, region in (([(100, 0)], None, "KR"), ([(-1, 1)], None, "KR"), ([(100, 1.5)], None, "KR"),
                                    ([(100, 1)], "FREE", "KR"), ([(100, 1)], None, "US")):
            with self.assertRaises(ValueError):
                summary(items, code, region)
