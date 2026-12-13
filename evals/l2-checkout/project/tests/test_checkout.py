import unittest

from checkout import summary


class Checkout(unittest.TestCase):
    def test_plain_order(self):
        self.assertEqual(summary([(1000, 2)]), {"subtotal": 2000, "discount": 0, "shipping": 3000, "total": 5000})
