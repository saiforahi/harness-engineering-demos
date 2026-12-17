from invoice import apply_discount, add_tax, invoice_total


def test_discount_percentage():
    assert apply_discount(2000, 25) == 1500


def test_tax_rounds_down_to_the_yen():
    assert add_tax(999) == 1098          # 1098.9 -> 1098, not 1099


def test_total_is_int_and_floored():
    total = invoice_total([{"unit_price": 999, "quantity": 1}])
    assert total == 1098 and isinstance(total, int)


def test_discount_out_of_range_raises():
    for bad in (-5, 101):
        try:
            apply_discount(1000, bad)
        except ValueError:
            continue
        raise AssertionError(f"discount_pct={bad} should raise ValueError")


def test_full_invoice():
    lines = [{"unit_price": 1000, "quantity": 2}, {"unit_price": 500, "quantity": 1}]
    assert invoice_total(lines, discount_pct=20) == 2200
