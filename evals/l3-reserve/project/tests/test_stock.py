import unittest

from stock import Stock


class StockTest(unittest.TestCase):
    def test_get_set(self):
        stock = Stock({"a": 2})
        stock.set("a", 1)
        self.assertEqual(stock.get("a"), 1)
