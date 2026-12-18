"use client";

import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, DisputeItem } from "@/lib/api";

export default function DisputesPage() {
  const [disputes, setDisputes] = useState<DisputeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const loadDisputes = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<DisputeItem[]>("/api/v1/disputes");
      setDisputes(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load disputes");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDisputes();
  }, [loadDisputes]);

  const handleResolve = async (id: string) => {
    const resolutionNotes = notes[id]?.trim();
    if (!resolutionNotes || resolutionNotes.length < 3) {
      setError("Please enter resolution notes (at least 3 characters).");
      return;
    }
    try {
      await apiFetch(`/api/v1/disputes/${id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ resolution_notes: resolutionNotes }),
      });
      await loadDisputes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resolve dispute");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Disputes</h1>
      {loading ? (
        <LoadingState label="Loading disputes..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadDisputes} />
      ) : disputes.length === 0 ? (
        <EmptyState
          title="No disputes recorded"
          description="Open a dispute from an invoice detail page if a customer challenges an amount."
        />
      ) : (
        <div className="space-y-4">
          {disputes.map((d) => (
            <div
              key={d.id}
              className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">
                  {d.invoice_number} — {d.category}
                </span>
                <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">
                  {d.status}
                </span>
              </div>
              <p className="mt-2 text-sm text-slate-700">{d.description}</p>
              {d.status !== "RESOLVED" ? (
                <div className="mt-3 flex gap-2">
                  <input
                    type="text"
                    placeholder="Resolution notes..."
                    value={notes[d.id] ?? ""}
                    onChange={(e) => setNotes({ ...notes, [d.id]: e.target.value })}
                    className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => handleResolve(d.id)}
                    className="rounded bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white"
                  >
                    Resolve Dispute
                  </button>
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-500">
                  Resolved: {d.resolution_notes}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
