from datetime import date
from decimal import Decimal

import pytest

from app.services.extraction import GeminiInvoice, parse_number, to_extraction
from app.services.verification import overall, verify
from app.utils import normalize
from scripts.scenarios import NORMAL, SCENARIOS

TODAY = date(2026, 12, 30)


def run(**changes):
    result = to_extraction(GeminiInvoice(**{**NORMAL, **changes}))
    return verify(result.data, result.confidence, result.unreadable, TODAY)


def codes(checks, status=None):
    return {c.rule_code for c in checks if c.status != "pass" and (status in (None, c.status))}


def test_correct_invoice_passes():
    assert overall(run()) == "pass", codes(run())


@pytest.mark.parametrize("field,rule", [
    ("subtotal", "SUBTOTAL"), ("tax_total", "TAX_TOTAL"),
    ("grand_total", "GRAND_TOTAL"), ("amount_due", "AMOUNT_DUE")])
def test_wrong_amount_fails(field, rule):
    assert rule in codes(run(**{field: "1.00"}), "fail")


def test_line_errors_fail():
    bad = [{**NORMAL["line_items"][0], "line_total": "5001.00", "tax_amount": "1.00"},
           NORMAL["line_items"][1]]
    assert {"LINE_1_TOTAL", "LINE_1_TAX"} <= codes(run(line_items=bad), "fail")


def test_tax_inclusive_line_totals_are_accepted():
    lines = [{**NORMAL["line_items"][0], "line_total": "5900.00"},
             {**NORMAL["line_items"][1], "line_total": "7080.00"}]
    assert overall(run(line_items=lines)) == "pass"


def test_decimal_rounding_is_exact():
    line = dict(description="x", quantity="3", unit_price="0.1", tax_rate="0",
                tax_amount="0.00", line_total="0.30")
    checks = run(line_items=[line], subtotal="0.30", tax_total="0.00",
                 grand_total="0.30", amount_due="0.30")
    assert overall(checks) == "pass"


@pytest.mark.parametrize("field", ["vendor_name", "invoice_number", "invoice_date",
                                   "currency", "grand_total"])
def test_required_fields(field):
    assert f"REQUIRED_{field.upper()}" in codes(run(**{field: None}), "fail")


def test_missing_values_are_never_a_pass():
    assert "SUBTOTAL" in codes(run(line_items=[]), "needs_human_review")


def test_dates_discount_and_confidence():
    assert "DATE_ORDER" in codes(run(due_date="2026-01-01"), "fail")
    assert "DATE_FUTURE" in codes(run(invoice_date="2027-02-01", due_date="2027-03-01"))
    assert "DISCOUNT" in codes(run(discount="99999"), "fail")
    low = run(field_confidence=[{"field": "grand_total", "level": "low"}])
    assert overall(low) == "needs_human_review"


@pytest.mark.parametrize("raw,expected", [
    ("1,234.50", "1234.50"), ("1,23,456.00", "123456.00"), ("INR 99", "99"),
    ("12,50", None), ("1.234,50", None), ("abc", None), ("NaN", None), ("1e99", None)])
def test_number_parsing(raw, expected):
    assert parse_number(raw) == (Decimal(expected) if expected else None)


def test_unparseable_values_are_marked_unreadable():
    result = to_extraction(GeminiInvoice(**{**NORMAL, "invoice_date": "01/02/26"}))
    assert result.data.invoice_date is None and "invoice_date" in result.unreadable


def test_normalisation():
    assert normalize.vendor_name("ACME Supplies Pvt. Ltd.") == normalize.vendor_name("Acme Supplies")
    assert normalize.identifier("INV-001 /a") == "inv001a"
    assert normalize.fuzzy_number("INV-O012") == normalize.fuzzy_number("1NV-12")


def test_five_scenarios():
    status = {}
    for name, _, data in SCENARIOS:
        result = to_extraction(GeminiInvoice(**data))
        status[name[0]] = overall(verify(result.data, {}, result.unreadable, TODAY))
    assert status == {"1": "pass", "2": "fail", "3": "fail", "4": "pass", "5": "fail"}
