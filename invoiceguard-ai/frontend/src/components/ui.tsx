import { AlertTriangle, CheckCircle2, CircleDashed, Eye, XCircle } from "lucide-react";

const tones: Record<string, [string, typeof Eye]> = {
  pass: ["bg-green-50 text-green-800 border-green-200", CheckCircle2],
  approved: ["bg-green-50 text-green-800 border-green-200", CheckCircle2],
  paid: ["bg-green-50 text-green-800 border-green-200", CheckCircle2],
  warning: ["bg-amber-50 text-amber-900 border-amber-300", AlertTriangle],
  needs_human_review: ["bg-amber-50 text-amber-900 border-amber-300", Eye],
  manual_review: ["bg-amber-50 text-amber-900 border-amber-300", Eye],
  fail: ["bg-red-50 text-red-800 border-red-200", XCircle],
  failed: ["bg-red-50 text-red-800 border-red-200", XCircle],
  rejected: ["bg-red-50 text-red-800 border-red-200", XCircle],
};

export const words = (s: string) => (s.charAt(0).toUpperCase() + s.slice(1)).replace(/_/g, " ");

export function Badge({ value }: { value: string }) {
  const [tone, Icon] = tones[value] ?? ["bg-paper border-rule", CircleDashed];
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${tone}`}>
      <Icon size={13} aria-hidden /> {words(value)}
    </span>
  );
}

export function ErrorNote({ message }: { message: string }) {
  if (!message) return null;
  return <p role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{message}</p>;
}

export const Loading = ({ what }: { what: string }) => <p role="status" className="text-sm">Loading {what}…</p>;
