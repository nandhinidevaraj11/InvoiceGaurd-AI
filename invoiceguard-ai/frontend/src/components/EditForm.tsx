import { Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import type { Detail, Line } from "../types";

export const FIELDS = [
  ["vendor_name", "Vendor name"], ["vendor_address", "Vendor address"], ["vendor_tax_id", "Vendor tax ID"],
  ["invoice_number", "Invoice number"], ["invoice_date", "Invoice date"], ["due_date", "Due date"],
  ["currency", "Currency"], ["po_number", "Purchase order"], ["subtotal", "Subtotal"],
  ["tax_total", "Tax total"], ["discount", "Discount"], ["grand_total", "Grand total"],
  ["amount_paid", "Already paid"], ["amount_due", "Amount due"],
] as const;

export const COLUMNS: [keyof Line, string][] = [
  ["description", "Description"], ["quantity", "Quantity"], ["unit_price", "Unit price"],
  ["tax_rate", "Tax %"], ["tax_amount", "Tax"], ["line_total", "Line total"],
];

const EMPTY: Line = { description: null, quantity: null, unit_price: null, tax_rate: null, tax_amount: null, line_total: null };

export default function EditForm({ invoice, busy, onSave, onCancel }: {
  invoice: Detail; busy: boolean; onSave: (body: unknown) => void; onCancel: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(FIELDS.map(([k]) => [k, invoice[k] ?? ""])));
  const [lines, setLines] = useState<Line[]>(invoice.line_items);
  const clean = (v: string | null) => v?.trim() || null;

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave({
      version: invoice.version,
      ...Object.fromEntries(FIELDS.map(([k]) => [k, clean(values[k])])),
      line_items: lines.map((l) => Object.fromEntries(COLUMNS.map(([k]) => [k, clean(l[k])]))),
    });
  }

  return (
    <form onSubmit={submit} className="panel space-y-4">
      <h2 className="font-bold">Correct the details</h2>
      <div className="grid sm:grid-cols-2 gap-3">
        {FIELDS.map(([key, label]) => (
          <label key={key} className="text-sm font-medium">{label}
            <input className="input mt-1" type={key.endsWith("date") ? "date" : "text"} value={values[key]}
              onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
          </label>
        ))}
      </div>
      <h3 className="font-semibold text-sm">Line items</h3>
      {lines.map((line, i) => (
        <fieldset key={i} className="grid grid-cols-2 sm:grid-cols-3 gap-2 border-t border-rule pt-2">
          <legend className="sr-only">Line {i + 1}</legend>
          {COLUMNS.map(([key, label]) => (
            <label key={key} className="text-xs">{label}
              <input className="input" value={line[key] ?? ""}
                onChange={(e) => setLines(lines.map((l, j) => (j === i ? { ...l, [key]: e.target.value } : l)))} />
            </label>
          ))}
          <button type="button" className="btn-secondary col-span-full justify-self-start" onClick={() => setLines(lines.filter((_, j) => j !== i))}>
            <Trash2 size={14} aria-hidden /> Remove line {i + 1}
          </button>
        </fieldset>
      ))}
      <button type="button" className="btn-secondary" onClick={() => setLines([...lines, EMPTY])}><Plus size={14} aria-hidden /> Add line</button>
      <div className="flex gap-2">
        <button className="btn-primary" disabled={busy}>Save and recheck</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
