"""Independent checks on invoice data. Pure Python and Decimal: no AI, no database."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
import uuid

from app.schemas.invoice import InvoiceData, plain

PASS, WARNING, REVIEW, FAIL = "pass", "warning", "needs_human_review", "fail"
_SEVERITY = {PASS: 0, WARNING: 1, REVIEW: 2, FAIL: 3}
TOLERANCE = Decimal("0.01")
KNOWN_CURRENCIES = {"AED", "AUD", "CAD", "CHF", "CNY", "EUR", "GBP", "HKD", "INR",
                    "JPY", "NZD", "SGD", "USD", "ZAR"}


@dataclass
class Check:
    rule_code: str
    status: str
    message: str
    matched_invoice_id: uuid.UUID | None = None


def overall(checks: list[Check]) -> str:
    return max((c.status for c in checks), key=_SEVERITY.__getitem__, default=PASS)


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _compare(code: str, label: str, printed: Decimal | None, *expected: Decimal) -> Check:
    if printed is None:
        return Check(code, REVIEW, f"{label} cannot be checked: the value is missing.")
    if any(abs(printed - money(e)) <= TOLERANCE for e in expected):
        return Check(code, PASS, f"{label} of {plain(printed)} agrees.")
    return Check(code, FAIL, f"{label} is {plain(printed)} but the calculation gives "
                             f"{plain(money(expected[0]))}.")


def verify(inv: InvoiceData, confidence: dict[str, str] | None = None,
           unreadable: list[str] | None = None, today: date | None = None) -> list[Check]:
    today = today or date.today()
    checks: list[Check] = []
    add = lambda code, status, msg: checks.append(Check(code, status, msg))

    required = {"vendor_name": "Vendor name", "invoice_number": "Invoice number",
                "invoice_date": "Invoice date", "currency": "Currency",
                "grand_total": "Grand total"}
    for field, label in required.items():
        present = getattr(inv, field) not in (None, "")
        add(f"REQUIRED_{field.upper()}", PASS if present else FAIL,
            f"{label} is present." if present else f"{label} is missing.")

    for field, label in {"vendor_address": "Vendor address", "vendor_tax_id": "Vendor tax ID",
                         "due_date": "Due date"}.items():
        if not getattr(inv, field):
            add(f"MISSING_{field.upper()}", WARNING, f"{label} is not on the invoice.")

    if inv.currency and inv.currency.upper() not in KNOWN_CURRENCIES:
        add("CURRENCY", WARNING, f"Currency '{inv.currency}' is not a recognised code.")
    if inv.invoice_date and inv.invoice_date > today:
        add("DATE_FUTURE", WARNING, "Invoice date is in the future.")
    if inv.invoice_date and inv.due_date and inv.due_date < inv.invoice_date:
        add("DATE_ORDER", FAIL, "Due date is earlier than the invoice date.")

    money_fields = ("subtotal", "tax_total", "discount", "grand_total", "amount_paid", "amount_due")
    if any((getattr(inv, f) or 0) < 0 for f in money_fields):
        add("NEGATIVE_AMOUNT", REVIEW, "A negative amount appears. This may be a credit note.")

    # Line items
    nets: list[Decimal | None] = []
    taxes: list[Decimal | None] = []
    if not inv.line_items:
        add("LINES", REVIEW, "No line items were found.")
    for i, line in enumerate(inv.line_items, 1):
        net = None
        if line.quantity is not None and line.unit_price is not None:
            net = money(line.quantity * line.unit_price)
        tax = line.tax_amount
        calculated_tax = tax  # used to judge the line total
        if net is not None and line.tax_rate is not None:
            expected_tax = money(net * line.tax_rate / 100)
            calculated_tax = expected_tax
            if tax is not None:
                checks.append(_compare(f"LINE_{i}_TAX", f"Line {i} tax", tax, expected_tax))
            else:
                tax = expected_tax
        if net is None:
            add(f"LINE_{i}_TOTAL", REVIEW, f"Line {i} cannot be checked: quantity or price is missing.")
        else:
            # Some invoices print line totals before tax, others after.
            options = [net] + ([net + calculated_tax] if calculated_tax is not None else [])
            checks.append(_compare(f"LINE_{i}_TOTAL", f"Line {i} total", line.line_total, *options))
        nets.append(net)
        taxes.append(tax)

    if nets and all(n is not None for n in nets):
        checks.append(_compare("SUBTOTAL", "Subtotal", inv.subtotal, sum(nets, Decimal(0))))
    else:
        add("SUBTOTAL", REVIEW, "Subtotal cannot be checked against the line items.")

    if taxes and all(t is not None for t in taxes):
        checks.append(_compare("TAX_TOTAL", "Tax total", inv.tax_total, sum(taxes, Decimal(0))))
    else:
        add("TAX_TOTAL", WARNING, "Tax total cannot be checked: line-level tax is not shown.")

    discount = inv.discount if inv.discount is not None else Decimal(0)
    if discount < 0 or (inv.subtotal is not None and discount > inv.subtotal):
        add("DISCOUNT", FAIL, "Discount must be between zero and the subtotal.")
    elif discount:
        add("DISCOUNT", WARNING, "A discount was applied. Confirm that it was agreed.")

    if inv.subtotal is not None and inv.tax_total is not None:
        checks.append(_compare("GRAND_TOTAL", "Grand total", inv.grand_total,
                               inv.subtotal - discount + inv.tax_total))
    else:
        add("GRAND_TOTAL", REVIEW, "Grand total cannot be checked: subtotal or tax is missing.")

    if inv.grand_total is not None:
        checks.append(_compare("AMOUNT_DUE", "Amount due", inv.amount_due,
                               inv.grand_total - (inv.amount_paid or 0)))

    for field in unreadable or []:
        add("UNREADABLE", REVIEW, f"The field '{field}' could not be read reliably.")
    for field, level in (confidence or {}).items():
        if level == "low":
            add("LOW_CONFIDENCE", REVIEW, f"The AI reported low confidence for '{field}'.")
    return checks
