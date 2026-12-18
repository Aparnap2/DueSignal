"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, EmailReviewItem, InvoiceItem, InvoiceListResponse } from "@/lib/api";

export default function ReviewQueuePage() {
  const [items, setItems] = useState<EmailReviewItem[]>([]);
  const [invoices, setInvoices] = useState<InvoiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [msgId, setMsgId] = useState("");
  const [sender, setSender] = useState("ap@client.test");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [selectedMatch, setSelectedMatch] = useState<Record<string, string>>({});

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [qData, invData] = await Promise.all([
        apiFetch<{ items: EmailReviewItem[] }>(
          "/api/v1/emails/review-queue?include_matched=true",
        ),
        apiFetch<InvoiceListResponse>("/api/v1/invoices?limit=200"),
      ]);
      setItems(qData.items);
      setInvoices(invData.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review queue");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const handleIngest = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await apiFetch<{ id: string }>("/api/v1/emails/ingest", {
        method: "POST",
        body: JSON.stringify({
          provider_message_id: msgId || `syn-${Date.now()}`,
          sender,
          subject,
          body,
          received_at: new Date().toISOString(),
        }),
      });
      await apiFetch(`/api/v1/emails/${res.id}/classify`, { method: "POST" });
      setMsgId("");
      setSubject("");
      setBody("");
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest/classify email");
    }
  };

  const handleManualMatch = async (emailId: string) => {
    const invoiceId = selectedMatch[emailId];
    if (!invoiceId) return;
    try {
      await apiFetch(`/api/v1/emails/${emailId}/match`, {
        method: "POST",
        body: JSON.stringify({ invoice_id: invoiceId }),
      });
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to match email");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Email Review Queue</h1>

      <form
        onSubmit={handleIngest}
        className="space-y-3 rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h2 className="text-base font-semibold">Ingest & Classify Synthetic Email</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            type="text"
            placeholder="Message ID (optional)"
            value={msgId}
            onChange={(e) => setMsgId(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm"
          />
          <input
            type="email"
            required
            placeholder="Sender email"
            value={sender}
            onChange={(e) => setSender(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Subject (e.g. Re: INV-1001)"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <textarea
          required
          rows={3}
          placeholder="Email body..."
          value={body}
          onChange={(e) => setBody(e.target.value)}
          className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
        />
        <button
          type="submit"
          className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white"
        >
          Ingest & Classify
        </button>
      </form>

      {error && <ErrorState message={error} onRetry={loadQueue} />}

      {loading ? (
        <LoadingState label="Loading email review queue..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No emails ingested yet"
          description="Use the form above to ingest and classify a synthetic customer reply."
        />
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-900">{item.subject}</h3>
                  <p className="text-xs text-slate-500">
                    From: {item.sender} · Status: {item.review_status}
                  </p>
                </div>
                {item.classification && (
                  <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-semibold">
                    {item.classification.category} ({item.classification.confidence})
                  </span>
                )}
              </div>
              <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{item.body}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                <span className="text-xs text-slate-500">
                  Linked Invoice: {item.linked_invoice_number ?? "Unmatched"}
                </span>
                <select
                  value={selectedMatch[item.id] ?? ""}
                  onChange={(e) =>
                    setSelectedMatch({ ...selectedMatch, [item.id]: e.target.value })
                  }
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                >
                  <option value="">Select invoice to link...</option>
                  {invoices.map((inv) => (
                    <option key={inv.id} value={inv.id}>
                      {inv.invoice_number} — {inv.customer_name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => handleManualMatch(item.id)}
                  className="rounded bg-slate-800 px-3 py-1 text-xs font-medium text-white"
                >
                  Confirm Match
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
