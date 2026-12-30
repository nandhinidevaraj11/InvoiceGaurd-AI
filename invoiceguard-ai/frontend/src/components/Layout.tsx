import { FileText, LayoutDashboard, LogOut, ShieldCheck, Upload } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { supabase } from "../services/supabase";

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/upload", label: "Upload", icon: Upload },
  { to: "/invoices", label: "Invoices", icon: FileText },
];

export default function Layout({ email }: { email: string }) {
  return (
    <div className="min-h-screen md:flex">
      <header className="bg-navy text-white md:w-56 md:shrink-0 md:min-h-screen p-3 md:p-4 flex md:flex-col gap-3 md:gap-6 flex-wrap items-center md:items-stretch">
        <p className="flex items-center gap-2 font-bold"><ShieldCheck size={20} aria-hidden /> InvoiceGuard AI</p>
        <nav className="flex md:flex-col gap-1">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) =>
              `flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium ${isActive ? "bg-action" : "hover:bg-white/10"}`}>
              <Icon size={16} aria-hidden /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="md:mt-auto ml-auto md:ml-0 text-xs">
          <p className="hidden md:block mb-2 break-all">{email}</p>
          <button className="flex items-center gap-2 cursor-pointer" onClick={() => supabase?.auth.signOut()}>
            <LogOut size={14} aria-hidden /> Sign out
          </button>
        </div>
      </header>
      <main className="flex-1 min-w-0 p-4 md:p-8"><Outlet /></main>
    </div>
  );
}
