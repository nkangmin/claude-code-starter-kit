from discounts import discount
from shipping import fee


def summary(items, code=None, region="KR"):
    """items: list of (unit_price, qty). qty is an int of at least 1 and unit_price an int of
    at least 0, otherwise ValueError. Returns a dict with "subtotal", "discount", "shipping"
    and "total" (subtotal - discount + shipping). Free shipping is judged after the discount."""
    raise NotImplementedError
