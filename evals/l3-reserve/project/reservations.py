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

    def reserve(self, user, key, sku, qty):
        raise NotImplementedError

    def confirm(self, user, key):
        raise NotImplementedError

    def cancel(self, user, key):
        raise NotImplementedError
