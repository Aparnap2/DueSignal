"use client";

import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, PromiseItem } from "@/lib/api";

export default function PromisesPage() {
  const [promises, setPromises] = useState<PromiseItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadPromises = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<PromiseItem[]>("/api/v1/promises");
      setPromises(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load promises");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPromises();
  }, [loadPromises]);

  const handleConfirm = async (id: string) => {
    try {
      await apiFetch(`/api/v1/promises/${id}/confirm`, { method: "POST" });
      await loadPromises();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm promise");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Payment Promises</h1>
      {loading ? (
        <LoadingState label="Loading payment promises..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadPromises} />
      ) : promises.length === 0 ? (
        <EmptyState
          title="No payment promises recorded"
          description="Record a payment promise from an invoice detail page."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice</th>
                <th className="px-4 py-3">Promised Date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {promises.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">{p.invoice_number}</td>
                  <td className="px-4 py-3 font-mono text-xs">
                    {p.promised_date}{" "}
                    {p.is_past_due_promise && (
                      <span className="ml-1 rounded bg-red-100 px-1.5 py-0.5 text-red-700">
                        Past Due
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">{p.status}</td>
                  <td className="px-4 py-3">
                    {p.status === "UNCONFIRMED" && (
                      <button
                        type="button"
                        onClick={() => handleConfirm(p.id)}
                        className="rounded bg-slate-900 px-3 py-1 text-xs text-white"
                      >
                        Confirm
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
