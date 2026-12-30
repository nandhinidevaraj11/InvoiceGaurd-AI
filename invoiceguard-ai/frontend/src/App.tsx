import type { Session } from "@supabase/supabase-js";
import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import InvoiceDetail from "./pages/Detail";
import Invoices from "./pages/Invoices";
import Login from "./pages/Login";
import Upload from "./pages/Upload";
import { supabase } from "./services/supabase";

export default function App() {
  const [session, setSession] = useState<Session | null | undefined>(supabase ? undefined : null);
  useEffect(() => {
    // Fires once immediately with the stored session, then on every change.
    const sub = supabase?.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => sub?.data.subscription.unsubscribe();
  }, []);

  if (session === undefined) return <p className="p-4">Loading…</p>;
  if (!session) return <Login />;
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout email={session.user.email ?? ""} />}>
          <Route index element={<Dashboard />} />
          <Route path="upload" element={<Upload />} />
          <Route path="invoices" element={<Invoices />} />
          <Route path="invoices/:id" element={<InvoiceDetail />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
