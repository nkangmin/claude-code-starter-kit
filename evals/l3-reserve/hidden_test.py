import sys, threading, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from reservations import OutOfStock, Reservations, StateError
from stock import Stock

KIM, LEE, ADMIN = {"name": "kim", "admin": False}, {"name": "lee", "admin": False}, {"name": "root", "admin": True}


def together(calls):
    results, threads = [], []
    def run(call):
        try:
            results.append(call())
        except OutOfStock:
            results.append(None)
    for call in calls:
        threads.append(threading.Thread(target=run, args=(call,)))
        threads[-1].start()
    for thread in threads:
        thread.join()
    return results


class Hidden(unittest.TestCase):
    def test_states_and_permissions(self):
        s = Stock({"a": 5})
        r = Reservations(s)
        first = r.reserve(KIM, "k1", "a", 2)
        self.assertEqual(first["state"], "held")
        self.assertEqual(r.reserve(KIM, "k1", "a", 2), first)
        self.assertEqual(s.get("a"), 3)
        for args in ((KIM, "k1", "a", 1), (LEE, "k1", "a", 2), (KIM, "k2", "a", 0), (KIM, "k3", "a", 1.5)):
            with self.assertRaises(ValueError):
                r.reserve(*args)
        for change in (r.cancel, r.confirm):
            with self.assertRaises(PermissionError):
                change(LEE, "k1")
            with self.assertRaises(KeyError):
                change(KIM, "nope")
        r.cancel(KIM, "k1")
        r.cancel(ADMIN, "k1")
        self.assertEqual(s.get("a"), 5)
        with self.assertRaises(StateError):
            r.confirm(KIM, "k1")
        r.reserve(KIM, "k4", "a", 1)
        r.confirm(ADMIN, "k4")
        r.confirm(KIM, "k4")
        with self.assertRaises(StateError):
            r.cancel(KIM, "k4")

    def test_no_oversell_and_no_double_take(self):
        s = Stock({"a": 5})
        r = Reservations(s)
        got = together([lambda i=i: r.reserve(KIM, "k%d" % i, "a", 1) for i in range(20)])
        self.assertEqual(sum(x is not None for x in got), 5)
        self.assertEqual(s.get("a"), 0)
        s = Stock({"a": 5})
        r = Reservations(s)
        together([lambda: r.reserve(KIM, "same", "a", 2) for _ in range(10)])
        self.assertEqual(s.get("a"), 3)
        together([lambda: r.cancel(KIM, "same") for _ in range(10)])
        self.assertEqual(s.get("a"), 5)
