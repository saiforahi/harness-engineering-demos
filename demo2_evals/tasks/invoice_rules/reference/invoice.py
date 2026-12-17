"""Invoice calculation for a small B2B billing service (amounts in JPY)."""


def line_total(unit_price, quantity):
    return unit_price * quantity


def apply_discount(subtotal, discount_pct):
    """Apply a percentage discount. discount_pct=10 means 10% off."""
    if not 0 <= discount_pct <= 100:
        raise ValueError(f"discount_pct must be 0-100, got {discount_pct}")
    return subtotal * (100 - discount_pct) // 100


def add_tax(amount, tax_rate=0.10):
    """Add consumption tax to an amount, rounded down to the yen."""
    return int(amount * (1 + tax_rate))


def invoice_total(lines, discount_pct=0, tax_rate=0.10):
    """lines: list of {"unit_price": int, "quantity": int}. Returns the amount to bill."""
    subtotal = sum(line_total(l["unit_price"], l["quantity"]) for l in lines)
    return add_tax(apply_discount(subtotal, discount_pct), tax_rate)
