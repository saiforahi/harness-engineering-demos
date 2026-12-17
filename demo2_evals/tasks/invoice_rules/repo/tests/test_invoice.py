from invoice import apply_discount, add_tax, invoice_total, line_total


def test_line_total():
    assert line_total(500, 3) == 1500


def test_discount_is_percentage():
    assert apply_discount(1000, 10) == 900


def test_tax_is_added():
    assert add_tax(1000) == 1100


def test_invoice_total():
    lines = [{"unit_price": 1000, "quantity": 2}, {"unit_price": 500, "quantity": 1}]
    assert invoice_total(lines, discount_pct=20) == 2200
