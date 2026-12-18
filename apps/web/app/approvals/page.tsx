"use client";

import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, EmailDraftItem } from "@/lib/api";

export default function DraftApprovalsPage() {
  const [drafts, setDrafts] = useState<EmailDraftItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [edits, setEdits] = useState<Record<string, { subject: string; body: string }>>({});

  const loadDrafts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<EmailDraftItem[]>("/api/v1/drafts");
      setDrafts(data);
      const initialEdits: Record<string, { subject: string; body: string }> = {};
      data.forEach((d) => {
        initialEdits[d.id] = { subject: d.subject, body: d.body };
      });
      setEdits(initialEdits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load drafts");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDrafts();
  }, [loadDrafts]);

  const handleApprove = async (id: string) => {
    setError(null);
    try {
      const draftEdit = edits[id];
      await apiFetch(`/api/v1/drafts/${id}/approve`, {
        method: "POST",
        body: JSON.stringify(draftEdit ?? {}),
      });
      await loadDrafts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to approve draft");
    }
  };

  const handleReject = async (id: string) => {
    setError(null);
    try {
      await apiFetch(`/api/v1/drafts/${id}/reject`, {
        method: "POST",
        body: JSON.stringify({ reason: "Rejected by operator in approval queue" }),
      });
      await loadDrafts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reject draft");
    }
  };

  const handleSimulateSend = async (id: string) => {
    setError(null);
    try {
      await apiFetch(`/api/v1/drafts/${id}/simulate-send`, { method: "POST" });
      await loadDrafts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to simulate send");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Draft Approval Queue</h1>
      {error && <ErrorState message={error} onRetry={loadDrafts} />}
      {loading ? (
        <LoadingState label="Loading drafts..." />
      ) : drafts.length === 0 ? (
        <EmptyState
          title="No follow-up drafts"
          description="Generate a draft from an eligible overdue invoice detail page."
        />
      ) : (
        <div className="space-y-4">
          {drafts.map((d) => (
            <div
              key={d.id}
              className="space-y-3 rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-slate-900">
                    {d.invoice_number} → {d.recipient_email}
                  </span>
                </div>
                <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-semibold">
                  {d.approval_status}
                </span>
              </div>

              {d.approval_status === "PENDING_APPROVAL" ? (
                <>
                  <input
                    type="text"
                    value={edits[d.id]?.subject ?? d.subject}
                    onChange={(e) =>
                      setEdits({
                        ...edits,
                        [d.id]: {
                          subject: e.target.value,
                          body: edits[d.id]?.body ?? d.body,
                        },
                      })
                    }
                    className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm font-medium"
                  />
                  <textarea
                    rows={5}
                    value={edits[d.id]?.body ?? d.body}
                    onChange={(e) =>
                      setEdits({
                        ...edits,
                        [d.id]: {
                          subject: edits[d.id]?.subject ?? d.subject,
                          body: e.target.value,
                        },
                      })
                    }
                    className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => handleApprove(d.id)}
                      className="rounded bg-emerald-700 px-4 py-1.5 text-sm font-medium text-white"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() => handleReject(d.id)}
                      className="rounded bg-red-700 px-4 py-1.5 text-sm font-medium text-white"
                    >
                      Reject
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <p className="text-sm font-medium text-slate-900">{d.subject}</p>
                  <p className="whitespace-pre-wrap text-sm text-slate-700">{d.body}</p>
                  {d.approval_status === "APPROVED" && (
                    <button
                      type="button"
                      onClick={() => handleSimulateSend(d.id)}
                      className="rounded bg-slate-900 px-4 py-1.5 text-sm font-medium text-white"
                    >
                      Simulate Send
                    </button>
                  )}
                  {d.simulated_sent_at && (
                    <p className="text-xs text-emerald-700">
                      Simulated delivery recorded at {d.simulated_sent_at}
                    </p>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
