"use client";

import { useParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, InvoiceDetail } from "@/lib/api";

export default function InvoiceDetailPage() {
  const params = useParams<{ id: string }>();
  const invoiceId = params.id;

  const [invoice, setInvoice] = useState<InvoiceDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [promiseDate, setPromiseDate] = useState("");
  const [disputeDesc, setDisputeDesc] = useState("");

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<InvoiceDetail>(`/api/v1/invoices/${invoiceId}`);
      setInvoice(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load invoice");
    } finally {
      setLoading(false);
    }
  }, [invoiceId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleGenerateDraft = async () => {
    setActionError(null);
    setActionMessage(null);
    try {
      await apiFetch(`/api/v1/followups/${invoiceId}/draft`, { method: "POST" });
      setActionMessage("Follow-up draft generated and sent to Draft Approvals queue.");
      await loadDetail();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to generate draft");
    }
  };

  const handleCreatePromise = async (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setActionMessage(null);
    try {
      await apiFetch("/api/v1/promises", {
        method: "POST",
        body: JSON.stringify({
          invoice_id: invoiceId,
          promised_date: promiseDate,
          confirm: true,
        }),
      });
      setPromiseDate("");
      setActionMessage("Payment promise confirmed and verification task created.");
      await loadDetail();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to record promise");
    }
  };

  const handleOpenDispute = async (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setActionMessage(null);
    try {
      await apiFetch("/api/v1/disputes", {
        method: "POST",
        body: JSON.stringify({
          invoice_id: invoiceId,
          category: "AMOUNT_MISMATCH",
          description: disputeDesc,
        }),
      });
      setDisputeDesc("");
      setActionMessage("Dispute opened. Routine reminders paused.");
      await loadDetail();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to open dispute");
    }
  };

  if (loading) return <LoadingState label="Loading invoice detail..." />;
  if (error) return <ErrorState message={error} onRetry={loadDetail} />;
  if (!invoice) return <EmptyState title="Not found" description="Invoice not found." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Invoice {invoice.invoice_number}
          </h1>
          <p className="text-sm text-slate-600">
            {invoice.customer_name} ({invoice.customer_email})
          </p>
        </div>
        <button
          type="button"
          onClick={handleGenerateDraft}
          disabled={!invoice.routine_reminder_eligible}
          className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-40"
        >
          Generate Follow-Up Draft
        </button>
      </div>

      {actionMessage && (
        <div className="rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
          {actionMessage}
        </div>
      )}
      {actionError && <ErrorState message={actionError} />}

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Amount</p>
          <p className="mt-1 font-mono text-lg font-bold">
            {invoice.currency} {invoice.amount}
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Effective Status</p>
          <p className="mt-1 text-lg font-semibold">{invoice.effective_status}</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Due Date / Overdue</p>
          <p className="mt-1 font-mono text-sm">
            {invoice.due_date} ({invoice.overdue_days}d)
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Reminder Eligible</p>
          <p className="mt-1 text-sm font-semibold">
            {invoice.routine_reminder_eligible ? "Yes" : "No"}
          </p>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <form
          onSubmit={handleCreatePromise}
          className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h2 className="text-base font-semibold">Record Confirmed Payment Promise</h2>
          <div className="mt-3 flex gap-2">
            <input
              type="date"
              required
              value={promiseDate}
              onChange={(e) => setPromiseDate(e.target.value)}
              className="rounded border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              className="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white"
            >
              Confirm Promise
            </button>
          </div>
        </form>

        <form
          onSubmit={handleOpenDispute}
          className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h2 className="text-base font-semibold">Open Dispute (Pauses Reminders)</h2>
          <div className="mt-3 flex gap-2">
            <input
              type="text"
              required
              minLength={3}
              placeholder="Describe invoice issue..."
              value={disputeDesc}
              onChange={(e) => setDisputeDesc(e.target.value)}
              className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              className="rounded bg-amber-700 px-3 py-1.5 text-sm font-medium text-white"
            >
              Open Dispute
            </button>
          </div>
        </form>
      </div>

      <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-semibold">Activity Summary</h2>
        <div className="mt-3 grid gap-4 text-xs text-slate-700 sm:grid-cols-2">
          <div>
            <p className="font-semibold text-slate-900">
              Linked Emails ({invoice.linked_emails.length})
            </p>
            <p className="font-semibold text-slate-900 mt-2">
              Promises ({invoice.promises.length})
            </p>
          </div>
          <div>
            <p className="font-semibold text-slate-900">
              Disputes ({invoice.disputes.length})
            </p>
            <p className="font-semibold text-slate-900 mt-2">
              Drafts ({invoice.drafts.length})
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
