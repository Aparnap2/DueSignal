"use client";

import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, AuditEventItem } from "@/lib/api";

export default function AuditHistoryPage() {
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAudit = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<AuditEventItem[]>("/api/v1/audit-events");
      setEvents(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audit events");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAudit();
  }, [loadAudit]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Audit Trail</h1>
      {loading ? (
        <LoadingState label="Loading audit events..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAudit} />
      ) : events.length === 0 ? (
        <EmptyState
          title="No audit events yet"
          description="Every import, classification, match, promise, dispute, approval, and simulated send is recorded here."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp (UTC)</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">Metadata</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-3 font-mono text-xs">{e.created_at}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{e.action}</td>
                  <td className="px-4 py-3 font-mono text-xs">
                    {e.entity_type}:{e.entity_id.slice(0, 8)}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">
                    {JSON.stringify(e.metadata)}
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
