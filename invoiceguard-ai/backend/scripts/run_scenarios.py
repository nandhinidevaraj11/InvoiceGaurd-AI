"""Run the five scenarios and write the actual results.

  python -m scripts.run_scenarios          # no AI: uses the printed values as stand-in input
  python -m scripts.run_scenarios --live   # real Gemini extraction (needs GEMINI_API_KEY)
"""
import hashlib
import sys
from datetime import datetime, timezone

from app.core.config import get_settings
from app.models.tables import Invoice
from app.services import duplicates, verification
from app.services.extraction import GeminiExtractor, GeminiInvoice, to_extraction
from app.utils import normalize
from scripts.scenarios import OUT, SCENARIOS, generate


def record(path, data):
    """An in-memory invoice with the same normalised keys the database stores."""
    return Invoice(
        original_filename=path.name, file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        vendor_name_norm=normalize.vendor_name(data.vendor_name),
        vendor_tax_id_norm=normalize.identifier(data.vendor_tax_id),
        invoice_number_norm=normalize.identifier(data.invoice_number),
        invoice_number_fuzzy=normalize.fuzzy_number(data.invoice_number),
        invoice_date=data.invoice_date, currency=data.currency, grand_total=data.grand_total,
        approval_status="pending", payment_status="unpaid")


def differences(expected, actual):
    found = []
    for name, want in expected.data.model_dump(mode="json").items():
        got = actual.data.model_dump(mode="json")[name]
        if name != "line_items" and want != got:
            found.append(f"{name}: expected {want!r}, got {got!r}")
        elif name == "line_items":
            if len(want) != len(got):
                found.append(f"line count: expected {len(want)}, got {len(got)}")
            for i, (a, b) in enumerate(zip(want, got), 1):
                found += [f"line {i} {k}: expected {a[k]!r}, got {b[k]!r}"
                          for k in a if k != "description" and a[k] != b[k]]
    return found


def main(live: bool):
    if not all((OUT / name).exists() for name, _, _ in SCENARIOS):
        generate()
    extractor = GeminiExtractor(get_settings())
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mode = (f"LIVE Gemini extraction, model `{get_settings().gemini_model}`" if live
            else "NO AI. Printed values were supplied as stand-in input; extraction is NOT tested")
    report = [f"## {'Live' if live else 'Offline'} run, {stamp}", "", f"Mode: {mode}.", ""]
    seen = []
    for name, title, printed in SCENARIOS:
        path = OUT / name
        expected = to_extraction(GeminiInvoice(**printed))
        report += [f"### {name}: {title}", ""]
        actual = expected
        if live:
            mime = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}[name[-3:]]
            try:
                actual = extractor.extract(path.read_bytes(), mime)
            except Exception as exc:
                report += [f"Extraction FAILED: {getattr(exc, 'message', type(exc).__name__)}", ""]
                continue
            diff = differences(expected, actual)
            report += ["Extraction differences from the printed values: "
                       + ("; ".join(diff) if diff else "none"), ""]
        current = record(path, actual.data)
        checks = verification.verify(actual.data, actual.confidence, actual.unreadable)
        for other in seen:
            match = duplicates.classify(current, other)
            if match:
                checks.append(verification.Check(
                    f"DUPLICATE_{match[0].upper()}",
                    verification.FAIL if match[0] == "exact" else verification.REVIEW,
                    f"{match[0]} duplicate of {other.original_filename}: {match[1]}"))
        seen.append(current)
        status = verification.overall(checks)
        report += [f"Verification result: **{status}**", "",
                   f"Human review needed before approval: "
                   f"{'yes, override reason required' if status != 'pass' else 'normal approval'}", ""]
        issues = [f"- `{c.rule_code}` ({c.status}): {c.message}" for c in checks if c.status != "pass"]
        report += (issues or ["- No problems identified."]) + [""]
    text = "\n".join(report)
    target = OUT.parent / f"results_{'live' if live else 'offline'}.md"
    target.write_text(text)
    print(text)
    print(f"\nSaved to {target}")


if __name__ == "__main__":
    main("--live" in sys.argv)
