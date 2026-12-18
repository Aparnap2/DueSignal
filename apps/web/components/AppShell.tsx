"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Overview" },
  { href: "/invoices", label: "Invoices" },
  { href: "/review-queue", label: "Email Review" },
  { href: "/promises", label: "Promises" },
  { href: "/disputes", label: "Disputes" },
  { href: "/follow-ups", label: "Follow-ups" },
  { href: "/approvals", label: "Draft Approvals" },
  { href: "/audit", label: "Audit Trail" },
  { href: "/settings", label: "Settings" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="border-b border-amber-300 bg-amber-50 px-6 py-2 text-xs text-amber-950">
        <strong>Synthetic Demo Environment:</strong> DueSignal V1 operates on
        synthetic invoices and simulated email delivery. No real emails are sent
        and no autonomous payment changes occur.
      </div>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div>
            <Link href="/" className="text-xl font-bold tracking-tight text-slate-900">
              DueSignal
            </Link>
            <p className="text-xs text-slate-500">
              Receivables Operations · AI-assisted · Human-controlled
            </p>
          </div>
          <nav className="flex flex-wrap gap-1">
            {NAV_ITEMS.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                    active
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>
    </div>
  );
}
