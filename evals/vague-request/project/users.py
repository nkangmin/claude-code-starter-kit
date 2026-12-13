def find(users, uid):
    for u in users:
        if u["id"] == uid:
            return u
    return None
