import threading

from auth import can_access

_lock = threading.Lock()


def refund(store, user, order_id, cents, key):
    with _lock:
        order = store.orders[order_id]
        if not can_access(user, order):
            raise PermissionError(order_id)
        seen = store.__dict__.setdefault("refund_keys", {})
        if key in seen:
            return seen[key]
        if type(cents) is not int or cents <= 0 or order["refunded"] + cents > order["paid"]:
            raise ValueError(cents)
        order["refunded"] += cents
        seen[key] = order["paid"] - order["refunded"]
        return seen[key]
