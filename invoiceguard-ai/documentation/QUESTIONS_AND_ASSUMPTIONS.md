# Questions for the council, and working assumptions

| # | Question | Assumption | If wrong |
|---|---|---|---|
| 1 | Which invoice formats arrive? E-invoices, multi-page, handwritten? | PDF, PNG, JPG up to 10 MB, one invoice per file, English | Bundled invoices would be merged into one record; other formats are rejected |
| 2 | Which fields are mandatory? | Vendor name, invoice number, date, currency, grand total; approval needs name, number, total | Invoices without a PO number could be approved when policy forbids it |
| 3 | Which currencies and tax rules apply (GST/VAT, reverse charge, rounding, withholding)? | Currency read from the invoice; line-level percentage tax; half-up rounding; 0.01 tolerance | Legitimate invoices flagged, or tax errors accepted |
| 4 | Is a discount applied before or after tax? | Grand total = subtotal − discount + tax as printed | Discounted invoices would fail the total check |
| 5 | What counts as a duplicate? Can a supplier reuse numbers each year? | Same vendor and number cannot be approved twice | Yearly renumbering would block valid invoices |
| 6 | How did the double payment happen? | The same invoice was entered twice | Another cause (two vendor records, part payments) may not be caught |
| 7 | What is the approval process? Limits, second approver? | One clerk approves; warnings need a written reason | No four-eyes control; a single user can approve anything |
| 8 | Who may use the system? | All listed clerks have the same rights | Staff may see or change more than they should |
| 9 | How long must records be kept, and who may delete them? | Keep everything; no deletion in the app | Possible breach of a retention or erasure rule |
| 10 | Which privacy law and data location apply? May invoices be sent to Google? | Synthetic data only until approved; paid Gemini tier for real data | Real use could be unlawful |
| 11 | How does this connect to the payment system? | No integration; "paid" is recorded by hand | Payments made elsewhere and not recorded are invisible to the check |
| 12 | Is there a payment history to import? | None | Duplicates of invoices paid before go-live are missed |
| 13 | How should credit notes be handled? | Flagged for human review | Credits could be processed wrongly |
