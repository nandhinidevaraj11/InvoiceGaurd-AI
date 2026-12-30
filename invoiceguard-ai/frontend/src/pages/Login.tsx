import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { ErrorNote } from "../components/ui";
import { supabase } from "../services/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function signIn(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const result = await supabase!.auth.signInWithPassword({ email, password });
    if (result.error) setError("Sign-in failed. Check your email and password.");
    setBusy(false);
  }

  return (
    <main className="min-h-screen grid place-items-center p-4">
      <form onSubmit={signIn} className="panel w-full max-w-sm space-y-4">
        <h1 className="flex items-center gap-2 text-xl font-bold"><ShieldCheck aria-hidden /> InvoiceGuard AI</h1>
        {!supabase && <ErrorNote message="Sign-in is not configured. Set the VITE_SUPABASE variables." />}
        <label className="block text-sm font-medium">Email
          <input className="input mt-1" type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="block text-sm font-medium">Password
          <input className="input mt-1" type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={busy || !supabase}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}
