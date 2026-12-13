def discount(code, subtotal):
    """Cents off a subtotal. "SAVE10": 10% of it, rounded half up to a whole cent.
    "FLAT500": 500, only when the subtotal is at least 3000. None or "": 0.
    Codes ignore case and surrounding spaces. Any other code: ValueError.
    Never more than the subtotal."""
    code = (code or "").strip().upper()
    if not code:
        return 0
    if code == "SAVE10":
        return (subtotal + 5) // 10
    if code == "FLAT500":
        return 500 if subtotal >= 3000 else 0
    raise ValueError("unknown code: " + code)
