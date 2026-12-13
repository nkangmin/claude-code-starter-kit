def discounted(cents, percent):
    """Price in integer cents after a percent discount, rounded down."""
    return cents * (100 - percent) // 100
