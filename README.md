<img width="959" height="411" alt="image" src="https://github.com/user-attachments/assets/2a0f2894-a7e8-4e06-a5d3-8969fe79cf3a" /># SmartDocs Associate Developer Challenge: 
The Invoice That Almost Got Paid : NANDHINI D

**InvoiceGuard AI**: Gemini reads the invoice, Python checks it, and a clerk decides.

## The problem, in my words

A city council accounts clerk receives supplier invoices as PDFs and scans. Typing them in is slow, mistakes are easy to miss, and the council has already paid one invoice twice. The clerk needs the details read automatically, the figures checked independently, possible duplicates pointed out, and the final say on whether an invoice is safe to approve.

## Questions I asked (and the answers), and questions I'd still ask

"I did not put questions to the council; I worked from the assumptions below.

**Still to ask:**
- Which fields are mandatory, and is a purchase order required?
- What exactly caused the double payment?
- Can a supplier reuse invoice numbers, for example each year?
- Which currencies, tax rules and discount rules apply?
- Is a second approver or a spending limit needed?
- Is there a payment history to import?
- May real invoices be sent to Google, and how long must records be kept?

## Assumptions I made

- One invoice per file (PDF, PNG or JPG, up to 10 MB), in English.
- Vendor name, invoice number, date, currency and grand total are required.
- Grand total = subtotal − discount + tax, with a tolerance of 0.01.
- The same vendor and invoice number cannot be approved twice.
- All clerks have equal rights. Overriding a warning needs a written reason.
- "Paid" is only a record. The app never makes or authorises a payment.
- Only synthetic invoices are used.



## What I built and how to run it

- Clerk sign-in limited to approved email addresses
- Invoice upload and structured extraction with Gemini
- Separate Python checks of totals, tax, dates and required fields, using Decimal
- Exact and potential duplicate detection, with database constraints against double approval
- Edit, approve, reject or manual review, with history
- Dashboard, search and original-document preview

**Stack:** React, TypeScript, Vite, Tailwind · Python, FastAPI, Pydantic, SQLAlchemy · Gemini · Supabase (PostgreSQL, Storage, Auth)

**Setup:** run `database/schema.sql` in Supabase, turn off public sign-ups, add clerk users, and copy each `.env.example` to `.env` and fill it in. Full steps and deployment: `documentation/SETUP.md`.

Backend (Windows CMD):

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
python -m scripts.check_setup
uvicorn app.main:app --reload
```

Frontend (second window):

```bat
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

## How I checked it works

**Automated, in the AI tool's build environment:**
- 42 pytest tests passed against PostgreSQL 16, with AI and storage replaced by test doubles. They cover calculations, required fields, duplicates, API endpoints, invalid input and concurrent approval.
- A browser test of the main workflow passed, with local stand-ins for Supabase and Gemini.

These runs do not prove the real Gemini or Supabase services behave the same way.

**On my own computer, with real services:**
- Setup check: [paste the result of `python -m scripts.check_setup`]
- Manual test: [say what you uploaded and what happened]

| Synthetic invoice | Expected | My result with real Gemini |
|---|---|---|
| 1. Correct invoice | All checks pass 
| 2. Wrong grand total | Total check fails 
| 3. No invoice number | Required field fails
| 4. Invoice 1 sent again | Duplicate flagged 
| 5. Poor scan, date hidden | Date needs review 
Upload them in this order from `documentation/test_invoices/`. See also `documentation/VERIFICATION_LOG.md`.

## How I used AI tools

I gave Claude (Anthropic) my specification and approved its proposed architecture. Claude then generated the application code, database schema, tests, synthetic invoices and documentation, and helped me fix setup problems on Windows. Testing during the build led to fixes, for example a case where a wrong line tax could let a wrong line total pass. At run time, Google Gemini reads the invoices; it does not check or approve them.

My own part: i connected GEMINI API, Database - Supabase (PostgreSQL, Storage, Auth), and pushed pushed into github .

## What I'd do next with more time

- Import past payments, so older duplicates are caught.
- Add a second-approver role.
- Process extraction in a background queue, with rate limiting.
- Improve vendor matching for different spellings.
- Add malware scanning and data retention controls.
- Measure extraction accuracy on a larger set of invoices.

## Demo
Demo Video of project - https://drive.google.com/file/d/19vmCQwYNUfEC-daX4DZq8VJh8ByDTF-a/view?usp=sharing
Dashboard Image - https://drive.google.com/file/d/1chXOxPNPsnXk5XJyyH8l_97Z3-fmQQyx/view?usp=sharing

