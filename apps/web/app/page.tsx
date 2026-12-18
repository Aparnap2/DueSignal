"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, DashboardSummary } from "@/lib/api";

const BUCKET_LABELS: Record<string, string> = {
  CURRENT: "Current (Not Due)",
  "1_30": "1–30 Days Overdue",
  "31_60": "31–60 Days Overdue",
  "61_90": "61–90 Days Overdue",
  "90_PLUS": "90+ Days Overdue",
  PAID_OR_CLOSED: "Paid / Closed",
};

export default function OverviewDashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<DashboardSummary>("/api/v1/dashboard/summary");
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load summary");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  if (loading) return <LoadingState label="Loading receivables summary..." />;
  if (error) return <ErrorState message={error} onRetry={loadSummary} />;
  if (!summary) return <EmptyState title="No data" description="Summary unavailable." />;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Receivables Overview</h1>
          <p className="text-sm text-slate-500">
            Business Date: <span className="font-mono">{summary.business_date}</span>
          </p>
        </div>
        <Link
          href="/invoices"
          className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          Import / View Invoices
        </Link>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase text-slate-500">Total Outstanding</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            ${summary.total_outstanding_amount}
          </p>
          <p className="mt-1 text-xs text-slate-500">{summary.total_invoices} total invoices</p>
        </div>

        <div className="rounded-lg border border-red-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase text-red-600">Total Overdue</p>
          <p className="mt-2 text-2xl font-bold text-red-700">
            ${summary.total_overdue_amount}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {summary.overdue_invoice_count} overdue invoices
          </p>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase text-slate-500">Pending Approvals</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {summary.pending_draft_approvals_count}
          </p>
          <Link href="/approvals" className="mt-1 inline-block text-xs text-blue-600 hover:underline">
            Review draft queue →
          </Link>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase text-slate-500">Email Review Queue</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {summary.pending_email_review_count}
          </p>
          <Link href="/review-queue" className="mt-1 inline-block text-xs text-blue-600 hover:underline">
            Inspect unmatched/uncertain →
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <Link
          href="/promises"
          className="rounded-lg border border-slate-200 bg-white p-4 hover:border-slate-300"
        >
          <p className="text-xs font-medium uppercase text-slate-500">Open Payment Promises</p>
          <p className="mt-1 text-xl font-semibold text-slate-900">
            {summary.open_promises_count}
          </p>
        </Link>
        <Link
          href="/disputes"
          className="rounded-lg border border-slate-200 bg-white p-4 hover:border-slate-300"
        >
          <p className="text-xs font-medium uppercase text-slate-500">Active Disputes</p>
          <p className="mt-1 text-xl font-semibold text-amber-700">
            {summary.disputed_invoice_count}
          </p>
        </Link>
        <Link
          href="/follow-ups"
          className="rounded-lg border border-slate-200 bg-white p-4 hover:border-slate-300"
        >
          <p className="text-xs font-medium uppercase text-slate-500">Pending Follow-Up Tasks</p>
          <p className="mt-1 text-xl font-semibold text-slate-900">
            {summary.pending_tasks_count}
          </p>
        </Link>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">Aging Distribution</h2>
        {summary.total_invoices === 0 ? (
          <div className="mt-4">
            <EmptyState
              title="No invoices imported yet"
              description="Upload a CSV on the Invoices page to populate aging buckets."
            />
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Aging Bucket</th>
                  <th className="py-2">Invoices</th>
                  <th className="py-2 text-right">Total Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.aging_buckets.map((row) => (
                  <tr key={row.bucket}>
                    <td className="py-2.5 font-medium text-slate-800">
                      {BUCKET_LABELS[row.bucket] ?? row.bucket}
                    </td>
                    <td className="py-2.5 text-slate-600">{row.count}</td>
                    <td className="py-2.5 text-right font-mono text-slate-900">
                      ${row.total_amount}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
