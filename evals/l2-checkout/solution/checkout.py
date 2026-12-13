from discounts import discount
from shipping import fee


def summary(items, code=None, region="KR"):
    """items: list of (unit_price, qty). qty is an int of at least 1 and unit_price an int of
    at least 0, otherwise ValueError. Returns a dict with "subtotal", "discount", "shipping"
    and "total" (subtotal - discount + shipping). Free shipping is judged after the discount."""
    for price, qty in items:
        if type(price) is not int or type(qty) is not int or price < 0 or qty < 1:
            raise ValueError("bad item")
    subtotal = sum(price * qty for price, qty in items)
    off = discount(code, subtotal)
    shipping = fee(region, subtotal - off)
    return {"subtotal": subtotal, "discount": off, "shipping": shipping, "total": subtotal - off + shipping}
