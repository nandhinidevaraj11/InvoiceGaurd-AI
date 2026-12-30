import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, ErrorNote, Loading, words } from "../components/ui";
import { useLoad } from "../hooks/useLoad";
import { api } from "../services/api";

const PAGE = 50;

export default function Invoices() {
  const [filters, setFilters] = useState({ q: "", approval_status: "", verification_status: "" });
  const [offset, setOffset] = useState(0);
  const query = new URLSearchParams({ ...filters, limit: String(PAGE), offset: String(offset) }).toString();
  const { data, error } = useLoad(() => api.list(query), query);
  const change = (key: string, value: string) => { setOffset(0); setFilters({ ...filters, [key]: value }); };
  const select = (key: "approval_status" | "verification_status", label: string, options: string[]) => (
    <select aria-label={label} className="input sm:w-52" value={filters[key]} onChange={(e) => change(key, e.target.value)}>
      <option value="">All {label.toLowerCase()}</option>
      {options.map((o) => <option key={o} value={o}>{words(o)}</option>)}
    </select>
  );

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">All invoices</h1>
      <div className="flex flex-col sm:flex-row gap-2">
        <input className="input sm:max-w-xs" placeholder="Search vendor, number or file" aria-label="Search"
          value={filters.q} onChange={(e) => change("q", e.target.value)} maxLength={100} />
        {select("approval_status", "Review statuses", ["pending", "manual_review", "approved", "rejected"])}
        {select("verification_status", "Check results", ["pass", "warning", "needs_human_review", "fail", "not_run"])}
      </div>
      <ErrorNote message={error} />
      {!data && !error && <Loading what="invoices" />}
      {data && (
        <>
          <div className="panel !p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left border-b border-rule">
                  {["Vendor", "Invoice number", "Invoice date", "Total", "Checks", "Review"].map((h) => (
                    <th key={h} className={`p-3 font-semibold ${h === "Total" ? "text-right" : ""}`}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-rule">
                {data.items.map((i) => (
                  <tr key={i.id} className="hover:bg-paper">
                    <td className="p-3"><Link className="text-action underline" to={`/invoices/${i.id}`}>{i.vendor_name ?? i.original_filename}</Link></td>
                    <td className="p-3">{i.invoice_number ?? "Not found"}</td>
                    <td className="p-3 whitespace-nowrap">{i.invoice_date ?? "Not found"}</td>
                    <td className="p-3 text-right whitespace-nowrap">{i.grand_total ? `${i.currency ?? ""} ${i.grand_total}` : "Not found"}</td>
                    <td className="p-3"><Badge value={i.verification_status} /></td>
                    <td className="p-3"><Badge value={i.payment_status === "paid" ? "paid" : i.approval_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!data.items.length && <p className="p-4 text-sm">No invoices match.</p>}
          </div>
          <div className="flex items-center gap-2 text-sm">
            <button className="btn-secondary" disabled={!offset} onClick={() => setOffset(offset - PAGE)}>Previous</button>
            <button className="btn-secondary" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>Next</button>
            <span>{data.total} invoices</span>
          </div>
        </>
      )}
    </div>
  );
}
