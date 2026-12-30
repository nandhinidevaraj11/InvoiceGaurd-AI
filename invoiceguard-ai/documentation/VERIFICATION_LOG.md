# Verification log

## What was actually run (in the build environment, not on the author's machine)
| Check | Result |
|---|---|
| `python -m pytest` (PostgreSQL 16, AI and storage stubbed) | 42 passed, also from a clean virtual environment |
| Concurrency tests repeated 15 times | 2 passed each time |
| `npm run build` (type check and production build) | Succeeded |
| `npm audit` | 0 vulnerabilities reported |
| Browser journey (`tests/e2e/run_e2e.py`), Supabase and Gemini replaced by local stand-ins | All 7 steps passed |
| Real Gemini extraction | **Not run: no API key** |
| Real Supabase, Render, Vercel | **Not run: no accounts** |

Problems found by testing and fixed: a wrong printed line tax could make a wrong line total pass;
a newer HTTP library logged outbound URLs; the setup script closed the Gemini client before use.

## Five scenarios

| Scenario | Expected extraction (printed on the file) | Expected checks | Offline result | Actual AI extraction | Human review |
|---|---|---|---|---|---|
| 1 Normal | INV-2026-0101, 2026-12-01, INR, total 12980.00, 2 lines | pass | pass | not run | Normal approval |
| 2 Wrong total | BH-774, subtotal 5500.00, tax 990.00, printed total 6940.00 | grand total fails (should be 6490.00) | fail, as expected | not run | Yes |
| 3 Missing data | No invoice number or tax ID, total 3540.00 | required number fails; cannot be approved | fail, as expected | not run | Yes |
| 4 Duplicate | Same as 1, image, number written `INV 2026 0101` | exact duplicate | fail, as expected | not run | Yes |
| 5 Poor scan | SE/0932, total 2832.00, date hidden by a blot | date unreadable | fail, on stand-in input only | not run | Yes |

Scenario 5 is the one most likely to differ with real AI: the model may misread other characters,
or guess the hidden date (2026-12-12 in the source). Compare every field with the image.

**How information was checked:** amounts are recalculated by `services/verification.py` with Decimal;
duplicates by `services/duplicates.py`; expected values come from `scripts/scenarios.py`, which
generated the files. Database-level duplicate and approval behaviour is covered by `tests/test_api.py`.

## Live results (to complete before submission)
Run `python -m scripts.run_scenarios --live`, open each image, and paste
`documentation/results_live.md` here. Record mismatches honestly.

## Offline run, 2026-12-30 02:01 UTC

Mode: NO AI. Printed values were supplied as stand-in input; extraction is NOT tested.

### 1_normal.pdf: Correct invoice

Verification result: **pass**

Human review needed before approval: normal approval

- No problems identified.

### 2_wrong_total.pdf: Grand total overstated by 450.00

Verification result: **fail**

Human review needed before approval: yes, override reason required

- `GRAND_TOTAL` (fail): Grand total is 6940.00 but the calculation gives 6490.00.

### 3_missing_number.pdf: No invoice number or tax ID

Verification result: **fail**

Human review needed before approval: yes, override reason required

- `REQUIRED_INVOICE_NUMBER` (fail): Invoice number is missing.
- `MISSING_VENDOR_TAX_ID` (warning): Vendor tax ID is not on the invoice.

### 4_duplicate_rescan.png: Invoice 1 sent again as an image

Verification result: **fail**

Human review needed before approval: yes, override reason required

- `DUPLICATE_EXACT` (fail): exact duplicate of 1_normal.pdf: vendor, invoice number, date and amount all match

### 5_poor_scan.jpg: Blurred, skewed scan with a blot over the invoice date

Verification result: **fail**

Human review needed before approval: yes, override reason required

- `REQUIRED_INVOICE_DATE` (fail): Invoice date is missing.
- `UNREADABLE` (needs_human_review): The field 'invoice_date' could not be read reliably.
