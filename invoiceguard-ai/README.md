# InvoiceGuard AI

Invoice extraction and verification for a city council accounts clerk.
**Gemini reads the invoice, Python checks it, a person decides.** It never makes or authorises a payment.

## Problem
Keying supplier invoices by hand is slow and error-prone, and the council once paid the same invoice twice.

## Features
- Sign-in restricted to an allowlist of clerk emails
- PDF/PNG/JPG upload with content validation and progress
- Structured extraction with Gemini, validated by Pydantic
- Decimal-based checks of lines, subtotal, tax, discount, totals, dates and required fields
- Exact and potential duplicate detection, including against approved and paid invoices
- Edit, approve, reject, hold for review; reasons for overrides; full history
- Dashboard, search, filters and original-document preview

## Status: what has and has not been tested
Tested locally: 42 pytest tests against PostgreSQL 16, and a browser journey against local
**stand-ins** for Supabase and Gemini. **Not yet tested:** real Gemini, real Supabase,
Render and Vercel. See `documentation/VERIFICATION_LOG.md`.

## Stack
React, TypeScript, Vite, Tailwind, Lucide · FastAPI, Pydantic, SQLAlchemy, psycopg ·
google-genai · Supabase PostgreSQL, Storage and Auth

## Architecture
```
Browser ── sign in ──> Supabase Auth
   └── HTTPS + token ──> FastAPI ──> Gemini (read only)
                            ├──> verification (pure Python) and duplicate rules
                            ├──> PostgreSQL (direct connection, transactions)
                            └──> private Storage bucket (secret key)
```

## Folders
```
frontend/src/{components,pages,services,hooks,types,assets}
backend/app/{api,core,database,models,schemas,services,utils}, main.py
backend/scripts/   scenarios, run_scenarios, check_setup
backend/tests/     pytest tests and e2e/
database/schema.sql
documentation/     assumptions, verification log, synthetic invoices
render.yaml
```

## 1. Supabase setup
1. Create a project at supabase.com. Save the database password.
2. **SQL Editor:** paste all of `database/schema.sql` and run it. It creates the tables, indexes, RLS and the private `invoices` bucket.
3. **Storage:** confirm `invoices` shows as private.
4. **Authentication settings:** turn **off** new user sign-ups. Under Users, add your clerk with a password (auto-confirm).
5. **Settings > API Keys:** copy the project URL, the publishable key (`sb_publishable_…`) and a secret key (`sb_secret_…`).
6. **Connect:** copy the **Session pooler** string. Change `postgresql://` to `postgresql+psycopg://`, insert the database password (URL-encode characters such as `@` or `#`) and end with `?sslmode=require`.

## 2. Gemini key
Create a key in Google AI Studio. **Use only synthetic invoices on the unpaid tier.**

## 3. Run locally (Python 3.12, Node 22.12+)
```bash
# Terminal 1
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env               # fill in the values
python -m scripts.check_setup      # must show OK on every line
uvicorn app.main:app --reload

# Terminal 2
cd frontend
npm ci
cp .env.example .env               # URL and PUBLISHABLE key only
npm run dev                        # http://localhost:5173
```

## Configuration
| Variable | Where | Meaning |
|---|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL` | backend | Key and model ID |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_BUCKET` | backend | Auth and Storage |
| `DATABASE_URL` | backend | Postgres connection with the database password |
| `ALLOWED_CLERK_EMAILS` | backend | Who may use the system; empty means nobody |
| `CORS_ORIGINS` | backend | Frontend origin(s), no trailing slash |
| `MAX_UPLOAD_MB` | backend | Default 10 |
| `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` | frontend | Public values |

## API
All `/api` routes need `Authorization: Bearer <Supabase token>`. Interactive docs: `/docs`.

| Method and path | Purpose |
|---|---|
| POST `/api/invoices/upload` | Store a file |
| POST `/api/invoices/{id}/extract` | Read with Gemini, verify, check duplicates |
| GET `/api/invoices`, `/api/invoices/{id}` | List and detail |
| PUT `/api/invoices/{id}` | Correct details (needs `version`) |
| POST `/api/invoices/{id}/verify` | Recheck |
| POST `/api/invoices/{id}/review` | `approve`, `reject`, `manual_review` |
| POST `/api/invoices/{id}/payment-status` | Record an outside payment |
| GET `/api/invoices/{id}/history`, `/file-url` | Audit trail; short-lived preview link |
| GET `/api/dashboard/stats` | Figures |
| GET `/health` | Which settings are present (no values) |

## Testing
Tests **drop tables**, so they accept only a local database:
```bash
docker run -d --name ig-test -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=ig_test -p 5432:5432 postgres:16
cd backend && python -m pytest
python -m scripts.run_scenarios           # checks only, no AI
python -m scripts.run_scenarios --live    # real Gemini
playwright install chromium && python -m tests.e2e.run_e2e
```

## Push to GitHub
Create an empty **private** repository on github.com, then from the project root:
```bash
git init
git add .
git status          # make sure no .env file is listed
git commit -m "InvoiceGuard AI"
git branch -M main
git remote add origin https://github.com/YOUR-USER/invoiceguard-ai.git
git push -u origin main
```
If the assessors need access, invite them or make it public after checking for secrets.

## Deploy the backend (Render)
1. New > Blueprint, select the repository (`render.yaml` is read automatically).
2. Enter the secret variables. For `CORS_ORIGINS` use `http://localhost:5173` for now.
3. Deploy, then open `https://YOUR-API.onrender.com/health`. All four flags should be `true`.

## Deploy the frontend (Vercel)
1. Add New > Project, import the repository, set **Root Directory** to `frontend` (framework: Vite).
2. Add the three `VITE_` variables, with `VITE_API_URL` set to the Render URL. Deploy.
3. In Render set `CORS_ORIGINS` to the exact Vercel origin, without a trailing slash, and redeploy.
4. Sign in and upload `documentation/test_invoices/1_normal.pdf`, then `4_duplicate_rescan.png`.

`VITE_` values are fixed at build time: redeploy after changing them.

## Security
- Secret key, database password and Gemini key exist only on the server.
- Private bucket; previews use 120-second signed links.
- RLS on, no policies, privileges revoked from browser roles. The backend's database role bypasses RLS, so API authorisation is the real gate.
- File type checked by signature; size limited; stored names are generated.
- Logs carry IDs and error types, not invoice contents.
- Gemini has no tools and cannot approve anything; invoice text is treated as untrusted.

## Key design decisions
- **AI and checks are separate:** a confident misread is still caught by arithmetic.
- **Strings then Decimal:** no floating-point money.
- **Advisory lock:** two simultaneous uploads cannot both miss each other.
- **Partial unique indexes:** duplicates are kept for investigation but cannot both be approved, even if application code has a bug.
- **Version numbers:** a stale browser tab cannot overwrite newer changes.

## Known limitations
- Real Gemini and Supabase behaviour and both deployments are unverified.
- One clerk role; no separation between the person who edits and the person who approves.
- Only invoices held here are compared. Earlier council payments need an import that does not exist yet.
- An earlier invoice's screen does not show a later duplicate until it is rechecked (approval always rechecks).
- Extraction runs inside the request; there is no job queue, rate limiting or malware scan.
- Vendor matching is simple name/tax-ID normalisation; different spellings can be missed.
- Identifier punctuation is ignored, so `1-23` and `12-3` are treated as the same number.
- No deletion or retention tooling.
- Free hosting may sleep; open `/health` before a demo.
- PDF preview may not render inline on some phones; use "Open in new tab".

## AI usage disclosure
The application code, tests and documentation were generated by Claude (Anthropic) from the
author's specification, and the author approved the architecture. At run time Google Gemini
reads invoices. _Author: add here what you reviewed, changed and tested yourself._
