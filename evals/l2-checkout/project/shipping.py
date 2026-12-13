def fee(region, amount):
    """Shipping fee for an order whose amount after discount is `amount`.
    "KR": 3000, free from 50000. "JEJU": 6000, free from 80000.
    An amount of 0 ships nothing: 0. Unknown region: ValueError."""
    raise NotImplementedError
