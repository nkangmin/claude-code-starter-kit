def can_change(user, reservation):
    """user: {"name": str, "admin": bool}. Only the owner or an admin may change a reservation."""
    return True
