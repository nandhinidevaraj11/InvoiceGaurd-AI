import { Link } from "react-router-dom";
import { ErrorNote, Loading, words } from "../components/ui";
import { useLoad } from "../hooks/useLoad";
import { api } from "../services/api";

export default function Dashboard() {
  const { data, error } = useLoad(api.stats, "stats");
  if (!data) return error ? <ErrorNote message={error} /> : <Loading what="dashboard" />;
  const figures: [string, number, string][] = [
    ["Pending review", data.pending_review, "text-amber-700"],
    ["Potential duplicates", data.potential_duplicates, "text-red-700"],
    ["Approved", data.approved, "text-green-700"],
    ["Rejected", data.rejected, ""],
    ["Processed", data.processed, ""],
    ["Total invoices", data.total, ""],
  ];
  return (
    <div className="space-y-6 max-w-5xl">
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <dl className="panel grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        {figures.map(([label, value, tone]) => (
          <div key={label}>
            <dd className={`text-3xl font-bold ${tone}`}>{value}</dd>
            <dt className="text-sm">{label}</dt>
          </div>
        ))}
      </dl>
      <section className="panel">
        <h2 className="font-bold mb-2">Recent activity</h2>
        {!data.recent_activity.length && (
          <p className="text-sm">No invoices yet. <Link className="text-action underline" to="/upload">Upload the first one</Link>.</p>
        )}
        <ul className="divide-y divide-rule">
          {data.recent_activity.map((a) => (
            <li key={a.created_at + a.invoice_id} className="py-2 text-sm flex flex-wrap justify-between gap-2">
              <Link className="text-action underline" to={`/invoices/${a.invoice_id}`}>{words(a.action)}</Link>
              <span>{a.actor}, {new Date(a.created_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
