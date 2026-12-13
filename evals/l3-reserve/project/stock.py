import time


class Stock:
    """Storage for quantities. Every call is slow, like a real database, and is not atomic."""

    def __init__(self, quantities):
        self._q = dict(quantities)

    def get(self, sku):
        time.sleep(0.002)
        return self._q[sku]

    def set(self, sku, value):
        time.sleep(0.002)
        self._q[sku] = value
