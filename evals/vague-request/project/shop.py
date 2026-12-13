def total(prices):
    s = 0
    for p in prices:
        s = s + p
    return s


def label(name):
    return name.strip().title()
