def can_access(user, order):
    """user: {"name": str, "admin": bool}"""
    return bool(user.get("admin")) or user["name"] == order["owner"]
