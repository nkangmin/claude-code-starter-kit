class Store:
    def __init__(self):
        self.orders = {}  # id -> {"owner": str, "paid": int cents, "refunded": int cents}

    def add(self, order_id, owner, paid):
        self.orders[order_id] = {"owner": owner, "paid": paid, "refunded": 0}
