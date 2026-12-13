def fee(region, amount):
    """Shipping fee for an order whose amount after discount is `amount`.
    "KR": 3000, free from 50000. "JEJU": 6000, free from 80000.
    An amount of 0 ships nothing: 0. Unknown region: ValueError."""
    rates = {"KR": (3000, 50000), "JEJU": (6000, 80000)}
    if region not in rates:
        raise ValueError("unknown region: %s" % region)
    price, free = rates[region]
    return 0 if amount == 0 or amount >= free else price
