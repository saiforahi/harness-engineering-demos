"""Invoice calculation for a small B2B billing service (amounts in JPY)."""


def line_total(unit_price, quantity):
    return unit_price * quantity


def apply_discount(subtotal, discount_pct):
    """Apply a percentage discount. discount_pct=10 means 10% off."""
    return subtotal - discount_pct


def add_tax(amount, tax_rate=0.10):
    """Add consumption tax to an amount."""
    return amount * tax_rate


def invoice_total(lines, discount_pct=0, tax_rate=0.10):
    """lines: list of {"unit_price": int, "quantity": int}. Returns the amount to bill."""
    subtotal = sum(line_total(l["unit_price"], l["quantity"]) for l in lines)
    discounted = apply_discount(subtotal, discount_pct)
    return round(add_tax(discounted, tax_rate))
