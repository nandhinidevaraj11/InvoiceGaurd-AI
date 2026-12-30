import { UploadCloud } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorNote } from "../components/ui";
import { api } from "../services/api";

const MAX = 10 * 1024 * 1024;

export default function Upload() {
  const [stage, setStage] = useState("");
  const [percent, setPercent] = useState(0);
  const [error, setError] = useState("");
  const [savedId, setSavedId] = useState("");
  const [over, setOver] = useState(false);
  const navigate = useNavigate();

  async function handle(file?: File) {
    if (!file || stage) return;
    setError(""); setSavedId(""); setPercent(0);
    if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) return setError("Choose a PDF, PNG, JPG or JPEG file.");
    if (file.size > MAX) return setError("The file is larger than 10 MB.");
    try {
      setStage("Uploading");
      const invoice = await api.upload(file, setPercent);
      setSavedId(invoice.id);
      setStage("Reading the invoice and checking it. This can take up to a minute");
      await api.extract(invoice.id);
      navigate(`/invoices/${invoice.id}`);
    } catch (e) {
      setError((e as Error).message);
      setStage("");
    }
  }

  return (
    <div className="space-y-4 max-w-2xl">
      <h1 className="text-2xl font-bold">Upload invoice</h1>
      <label
        className={`panel flex flex-col items-center gap-2 border-2 border-dashed py-14 text-center cursor-pointer focus-within:border-action ${over ? "border-action bg-blue-50" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); handle(e.dataTransfer.files[0]); }}>
        <UploadCloud size={36} aria-hidden />
        <span className="font-semibold">Drop an invoice here or choose a file</span>
        <span className="text-sm">PDF, PNG or JPG, up to 10 MB</span>
        <input type="file" className="sr-only" accept=".pdf,.png,.jpg,.jpeg" disabled={!!stage}
          onChange={(e) => { handle(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      {stage && (
        <div role="status" className="panel space-y-2">
          <p className="text-sm font-medium">{stage}…</p>
          <progress className="w-full" max={100} value={savedId ? undefined : percent} />
        </div>
      )}
      <ErrorNote message={error} />
      {error && savedId && (
        <p className="text-sm">The file is saved. <Link className="text-action underline" to={`/invoices/${savedId}`}>Open it to retry or enter the details yourself</Link>.</p>
      )}
    </div>
  );
}
