def discount(code, subtotal):
    """Cents off a subtotal. "SAVE10": 10% of it, rounded half up to a whole cent.
    "FLAT500": 500, only when the subtotal is at least 3000. None or "": 0.
    Codes ignore case and surrounding spaces. Any other code: ValueError.
    Never more than the subtotal."""
    raise NotImplementedError
