-- InvoiceGuard AI schema. Run once in the Supabase SQL editor. Safe to re-run.
create extension if not exists pgcrypto;

create table if not exists invoices (
  id uuid primary key default gen_random_uuid(),
  original_filename text not null,
  file_path text not null unique,
  mime_type text not null,
  file_sha256 char(64) not null,
  vendor_name text, vendor_address text, vendor_tax_id text,
  vendor_name_norm text, vendor_tax_id_norm text,
  invoice_number text, invoice_number_norm text, invoice_number_fuzzy text,
  invoice_date date, due_date date,
  currency text, po_number text,
  subtotal numeric(20,6), tax_total numeric(20,6), discount numeric(20,6),
  grand_total numeric(20,6), amount_paid numeric(20,6), amount_due numeric(20,6),
  field_confidence jsonb not null default '{}',
  unreadable_fields jsonb not null default '[]',
  raw_extraction jsonb,
  processing_status text not null default 'uploaded'
    check (processing_status in ('uploaded','processing','extracted','failed')),
  verification_status text not null default 'not_run'
    check (verification_status in ('not_run','pass','warning','fail','needs_human_review')),
  approval_status text not null default 'pending'
    check (approval_status in ('pending','manual_review','approved','rejected')),
  payment_status text not null default 'unpaid' check (payment_status in ('unpaid','paid')),
  latest_run_id uuid,
  version integer not null default 1,
  uploaded_by text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint approved_needs_identity check (
    approval_status <> 'approved' or
    (processing_status = 'extracted' and coalesce(vendor_name_norm,'') <> ''
     and coalesce(invoice_number_norm,'') <> '' and grand_total is not null))
);

-- Duplicates may be stored for investigation, but only one of them can be approved.
create unique index if not exists uq_approved_vendor_number
  on invoices (vendor_name_norm, invoice_number_norm) where approval_status = 'approved';
create unique index if not exists uq_approved_taxid_number
  on invoices (vendor_tax_id_norm, invoice_number_norm)
  where approval_status = 'approved' and vendor_tax_id_norm is not null;
create unique index if not exists uq_approved_file
  on invoices (file_sha256) where approval_status = 'approved';

create index if not exists ix_invoices_hash on invoices (file_sha256);
create index if not exists ix_invoices_vendor on invoices (vendor_name_norm);
create index if not exists ix_invoices_taxid on invoices (vendor_tax_id_norm);
create index if not exists ix_invoices_number on invoices (invoice_number_fuzzy);
create index if not exists ix_invoices_created on invoices (created_at desc);

create table if not exists invoice_line_items (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references invoices(id) on delete cascade,
  position integer not null,
  description text,
  quantity numeric(20,6), unit_price numeric(20,6), tax_rate numeric(20,6),
  tax_amount numeric(20,6), line_total numeric(20,6),
  unique (invoice_id, position)
);

create table if not exists invoice_verification_results (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references invoices(id) on delete cascade,
  run_id uuid not null,
  rule_code text not null,
  status text not null check (status in ('pass','warning','fail','needs_human_review')),
  message text not null,
  matched_invoice_id uuid references invoices(id) on delete set null,
  created_at timestamptz not null default now()
);
create index if not exists ix_results_run on invoice_verification_results (invoice_id, run_id);

create table if not exists invoice_review_history (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references invoices(id) on delete cascade,
  actor text not null,
  action text not null,
  reason text,
  changes jsonb,
  created_at timestamptz not null default clock_timestamp()
);
create index if not exists ix_history_invoice on invoice_review_history (invoice_id, created_at);

-- Browser roles get nothing: RLS is on with no policies, and privileges are revoked.
alter table invoices enable row level security;
alter table invoice_line_items enable row level security;
alter table invoice_verification_results enable row level security;
alter table invoice_review_history enable row level security;
revoke all on invoices, invoice_line_items, invoice_verification_results,
  invoice_review_history from anon, authenticated;

-- Private bucket for original files (skipped outside Supabase).
do $$ begin
  if to_regclass('storage.buckets') is not null then
    insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
    values ('invoices','invoices',false,10485760,array['application/pdf','image/png','image/jpeg'])
    on conflict (id) do update set public = false;
  end if;
end $$;
