"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { apiFetch, FollowUpTaskItem } from "@/lib/api";

export default function FollowUpsPage() {
  const [tasks, setTasks] = useState<FollowUpTaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<FollowUpTaskItem[]>("/api/v1/followups/tasks");
      setTasks(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tasks");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Follow-Up Task Queue</h1>
      {loading ? (
        <LoadingState label="Loading follow-up tasks..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadTasks} />
      ) : tasks.length === 0 ? (
        <EmptyState
          title="No follow-up tasks"
          description="Confirming a payment promise or scheduling next actions creates tasks here."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Due</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tasks.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-3 font-medium text-blue-600">
                    <Link href={`/invoices/${t.invoice_id}`} className="hover:underline">
                      {t.invoice_number}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{t.action_type}</td>
                  <td className="px-4 py-3 text-slate-700">{t.reason}</td>
                  <td className="px-4 py-3 font-mono text-xs">{t.due_at.slice(0, 10)}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{t.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
