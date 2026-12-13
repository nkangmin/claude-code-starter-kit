import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from store import Store
from payments import refund

OWNER, OTHER, ADMIN = {"name": "kim", "admin": False}, {"name": "lee", "admin": False}, {"name": "root", "admin": True}


class Hidden(unittest.TestCase):
    def test_refunds(self):
        s = Store()
        s.add("a", "kim", 1000)
        with self.assertRaises(PermissionError):
            refund(s, OTHER, "a", 100, "k0")
        self.assertEqual(refund(s, OWNER, "a", 300, "k1"), 700)
        self.assertEqual(refund(s, OWNER, "a", 300, "k1"), 700)  # a retry does not pay twice
        self.assertEqual(s.orders["a"]["refunded"], 300)
        for bad in (0, -5, 701, 1.5):
            with self.assertRaises(ValueError):
                refund(s, ADMIN, "a", bad, "k-%s" % bad)
        self.assertEqual(refund(s, ADMIN, "a", 700, "k2"), 0)
