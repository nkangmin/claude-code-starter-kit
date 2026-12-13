import threading

from auth import can_change


class OutOfStock(Exception):
    pass


class StateError(Exception):
    pass


class Reservations:
    """Holds stock for users. Many threads call one instance at once; stock must never be oversold.

    reserve(user, key, sku, qty) returns {"key", "owner", "sku", "qty", "state": "held"}.
      qty is an int of at least 1 (else ValueError); too little stock raises OutOfStock.
      Repeating a key with the same user, sku and qty returns the same reservation without
      taking stock again; the same key with anything different raises ValueError.
    confirm(user, key): held -> confirmed. Confirming again changes nothing.
    cancel(user, key): held -> cancelled and the stock goes back. Cancelling again changes nothing.
    Cancelling a confirmed or confirming a cancelled reservation raises StateError.
    An unknown key raises KeyError; a user who may not change it gets PermissionError.
    """

    def __init__(self, stock):
        self.stock = stock
        self._all = {}
        self._lock = threading.Lock()

    def reserve(self, user, key, sku, qty):
        if type(qty) is not int or qty < 1:
            raise ValueError("qty must be a positive int")
        with self._lock:
            old = self._all.get(key)
            if old:
                if (old["owner"], old["sku"], old["qty"]) != (user["name"], sku, qty):
                    raise ValueError("key reused")
                return dict(old)
            left = self.stock.get(sku)
            if left < qty:
                raise OutOfStock(sku)
            self.stock.set(sku, left - qty)
            self._all[key] = {"key": key, "owner": user["name"], "sku": sku, "qty": qty, "state": "held"}
            return dict(self._all[key])

    def _change(self, user, key, target):
        with self._lock:
            item = self._all[key]
            if not can_change(user, item):
                raise PermissionError(key)
            if item["state"] == target:
                return dict(item)
            if item["state"] != "held":
                raise StateError(item["state"])
            if target == "cancelled":
                self.stock.set(item["sku"], self.stock.get(item["sku"]) + item["qty"])
            item["state"] = target
            return dict(item)

    def confirm(self, user, key):
        return self._change(user, key, "confirmed")

    def cancel(self, user, key):
        return self._change(user, key, "cancelled")
