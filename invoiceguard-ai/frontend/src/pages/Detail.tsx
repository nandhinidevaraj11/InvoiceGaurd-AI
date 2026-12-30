import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import EditForm, { COLUMNS, FIELDS } from "../components/EditForm";
import { Badge, ErrorNote, Loading, words } from "../components/ui";
import { useLoad } from "../hooks/useLoad";
import { api } from "../services/api";
import type { Detail } from "../types";

export default function InvoiceDetail() {
  const { id = "" } = useParams();
  // Keyed by id so no state carries over when following a duplicate link.
  return <View key={id} id={id} />;
}

function View({ id }: { id: string }) {
  const { data: invoice, error: loadError, setData, reload } = useLoad(() => api.get(id), id);
  const history = useLoad(() => api.history(id), `${id}:${invoice?.version}`);
  const [url, setUrl] = useState("");
  const [previewError, setPreviewError] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);

  const loadPreview = () => api.fileUrl(id).then((r) => { setUrl(r.url); setPreviewError(""); })
    .catch((e) => setPreviewError(e.message));
  useEffect(() => { loadPreview(); }, [id]);

  async function act(action: () => Promise<Detail>) {
    setBusy(true); setError("");
    try {
      setData(await action());
      setReason(""); setEditing(false);
    } catch (e) {
      setError((e as Error).message);
      reload(); history.reload(); // a refused approval still records fresh check results
    } finally {
      setBusy(false);
    }
  }

  if (!invoice) return loadError ? <ErrorNote message={loadError} /> : <Loading what="invoice" />;
  const approved = invoice.approval_status === "approved";
  const paid = invoice.payment_status === "paid";
  const extracted = invoice.processing_status === "extracted";
  const problems = invoice.results.filter((r) => r.status !== "pass");
  const passed = invoice.results.filter((r) => r.status === "pass");
  const duplicates = problems.filter((r) => r.rule_code.startsWith("DUPLICATE"));
  const review = (action: string) => act(() => api.review(id, action, reason, invoice.version));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-2xl font-bold mr-2">{invoice.vendor_name ?? invoice.original_filename}</h1>
        <Badge value={invoice.verification_status} />
        <Badge value={invoice.approval_status} />
        {paid && <Badge value="paid" />}
      </div>

      {duplicates.length > 0 && (
        <section className="rounded-lg border-2 border-red-600 bg-red-50 p-4">
          <h2 className="font-bold text-red-800">Possible duplicate. Check before paying.</h2>
          <ul className="text-sm mt-1 space-y-1">
            {duplicates.map((d, i) => (
              <li key={i}>{d.message}{" "}
                {d.matched_invoice_id && <Link className="text-action underline" to={`/invoices/${d.matched_invoice_id}`}>Open the match</Link>}
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="grid xl:grid-cols-2 gap-4 items-start">
        <section className="panel xl:sticky xl:top-4">
          <h2 className="font-bold mb-2">Original document</h2>
          <ErrorNote message={previewError} />
          {url && (invoice.mime_type === "application/pdf"
            ? <iframe title="Original invoice" src={url} className="w-full h-[70vh] border border-rule" />
            : <img alt="Original invoice" src={url} className="max-w-full border border-rule" />)}
          <p className="text-sm mt-2 flex flex-wrap gap-3">
            <button className="text-action underline cursor-pointer" onClick={loadPreview}>Refresh preview link</button>
            {url && <a className="text-action underline" href={url} target="_blank" rel="noreferrer">Open in new tab</a>}
          </p>
        </section>

        <div className="space-y-4 min-w-0">
          {!editing && (
            <section className="panel">
              <h2 className="font-bold mb-2">Checks</h2>
              {!invoice.results.length && <p className="text-sm">Not checked yet.</p>}
              {invoice.results.length > 0 && !problems.length && <p className="text-sm text-green-800">All checks passed. Still compare the figures with the document.</p>}
              <ul className="space-y-2">
                {problems.map((r, i) => <li key={i} className="flex gap-2 items-start text-sm"><Badge value={r.status} /><span>{r.message}</span></li>)}
              </ul>
              {passed.length > 0 && (
                <details className="mt-3 text-sm">
                  <summary className="cursor-pointer">{passed.length} checks passed</summary>
                  <ul className="mt-1 list-disc pl-5">{passed.map((r, i) => <li key={i}>{r.message}</li>)}</ul>
                </details>
              )}
            </section>
          )}

          {editing ? (
            <EditForm invoice={invoice} busy={busy} onCancel={() => setEditing(false)}
              onSave={(body) => act(() => api.update(id, body))} />
          ) : (
            <section className="panel">
              <h2 className="font-bold mb-2">Extracted details</h2>
              <dl className="grid sm:grid-cols-2 gap-x-6">
                {FIELDS.map(([key, label]) => {
                  const level = invoice.field_confidence[key];
                  const unreadable = invoice.unreadable_fields.includes(key);
                  return (
                    <div key={key} className="flex justify-between gap-3 border-b border-rule py-1.5 text-sm">
                      <dt>{label}</dt>
                      <dd className="text-right font-semibold break-words min-w-0">
                        {invoice[key] ?? <span className="font-normal italic">{unreadable ? "Unreadable" : "Not found"}</span>}
                        {level && <span className={`block text-xs font-normal ${level === "low" ? "text-red-700" : ""}`}>AI confidence: {level}</span>}
                      </dd>
                    </div>
                  );
                })}
              </dl>
              <p className="text-xs mt-2">Confidence is the AI’s own estimate, not a measured accuracy.</p>
              <div className="overflow-x-auto mt-4">
                <table className="w-full text-sm">
                  <thead><tr className="border-b border-rule">{COLUMNS.map(([k, l]) => <th key={k} className={`p-1.5 ${k === "description" ? "text-left" : "text-right"}`}>{l}</th>)}</tr></thead>
                  <tbody>{invoice.line_items.map((line, i) => (
                    <tr key={i} className="border-b border-rule">
                      {COLUMNS.map(([k]) => <td key={k} className={`p-1.5 ${k === "description" ? "" : "text-right"}`}>{line[k] ?? "–"}</td>)}
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </section>
          )}

          <section className="panel space-y-3">
            <h2 className="font-bold">Review</h2>
            <ErrorNote message={error} />
            {paid ? <p className="text-sm">Recorded as paid. No further review is possible.</p> : (
              <>
                <label className="block text-sm font-medium">Reason (needed to reject, hold, or override a warning)
                  <textarea className="input mt-1" rows={2} maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
                </label>
                <div className="flex flex-wrap gap-2">
                  {!approved && <button className="btn-primary" disabled={busy || !extracted || editing} onClick={() => review("approve")}>Approve</button>}
                  <button className="btn-secondary" disabled={busy || editing} onClick={() => review("manual_review")}>Send to manual review</button>
                  {!approved && <button className="btn-secondary !text-red-700" disabled={busy || editing} onClick={() => review("reject")}>Reject</button>}
                  {approved && <button className="btn-secondary" disabled={busy} onClick={() => act(() => api.payment(id, "paid", reason, invoice.version))}>Record as paid elsewhere</button>}
                </div>
                {!approved && (
                  <div className="flex flex-wrap gap-2 border-t border-rule pt-3">
                    <button className="btn-secondary" disabled={busy || editing} onClick={() => setEditing(true)}>Edit details</button>
                    <button className="btn-secondary" disabled={busy || editing} onClick={() => act(() => api.extract(id))}>
                      {extracted ? "Extract again (replaces edits)" : "Extract with AI"}
                    </button>
                    <button className="btn-secondary" disabled={busy || editing || !extracted} onClick={() => act(() => api.verify(id))}>Recheck</button>
                  </div>
                )}
                {busy && <p role="status" className="text-sm">Working…</p>}
              </>
            )}
            <p className="text-xs">InvoiceGuard never makes or authorises a payment.</p>
          </section>

          <section className="panel">
            <h2 className="font-bold mb-2">History</h2>
            <ErrorNote message={history.error} />
            <ul className="divide-y divide-rule text-sm">
              {history.data?.map((h) => (
                <li key={h.created_at} className="py-2">
                  <strong>{words(h.action)}</strong> by {h.actor}, {new Date(h.created_at).toLocaleString()}
                  {h.reason && <p>Reason: {h.reason}</p>}
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
