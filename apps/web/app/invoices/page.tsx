"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import {
  apiFetch,
  InvoiceImportResult,
  InvoiceItem,
  InvoiceListResponse,
} from "@/lib/api";

export default function InvoicesPage() {
  const [invoices, setInvoices] = useState<InvoiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [importResult, setImportResult] = useState<InvoiceImportResult | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const loadInvoices = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter) params.set("status", statusFilter);
      const data = await apiFetch<InvoiceListResponse>(
        `/api/v1/invoices?${params.toString()}`,
      );
      setInvoices(data.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load invoices");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter]);

  useEffect(() => {
    void loadInvoices();
  }, [loadInvoices]);

  const handleImport = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) {
      setUploadError("Please select a .csv file to upload.");
      return;
    }
    setUploading(true);
    setUploadError(null);
    setImportResult(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiFetch<InvoiceImportResult>("/api/v1/invoices/import", {
        method: "POST",
        body: formData,
      });
      setImportResult(res);
      await loadInvoices();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "CSV import failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Invoices</h1>

      <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Import Invoice CSV</h2>
        <p className="mt-1 text-xs text-slate-500">
          Required columns: invoice_number, customer_name, customer_email, amount,
          currency, issue_date, due_date
        </p>
        <form onSubmit={handleImport} className="mt-3 flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm text-slate-700"
          />
          <button
            type="submit"
            disabled={uploading}
            className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {uploading ? "Importing..." : "Upload CSV"}
          </button>
        </form>

        {uploadError && (
          <div className="mt-3 rounded border border-red-200 bg-red-50 p-3 text-xs text-red-800">
            {uploadError}
          </div>
        )}

        {importResult && (
          <div className="mt-4 rounded border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-950">
            <p className="font-semibold">
              Import Batch Completed ({importResult.filename}):{" "}
              {importResult.imported_count} imported,{" "}
              {importResult.skipped_duplicate_count} duplicates skipped,{" "}
              {importResult.error_count} errors.
            </p>
            {importResult.errors.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 pl-5 text-red-800">
                {importResult.errors.map((err) => (
                  <li key={err.row_number}>
                    Row {err.row_number} ({err.invoice_number ?? "N/A"}): {err.error}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="flex flex-wrap items-center gap-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search invoice # or customer..."
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="OVERDUE">Overdue</option>
          <option value="OPEN">Open</option>
          <option value="DISPUTED">Disputed</option>
          <option value="PAID">Paid</option>
          <option value="CLOSED">Closed</option>
        </select>
      </section>

      {loading ? (
        <LoadingState label="Loading invoices..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadInvoices} />
      ) : invoices.length === 0 ? (
        <EmptyState
          title="No matching invoices"
          description="Upload a CSV above or adjust your search/status filter."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Overdue</th>
                <th className="px-4 py-3">Bucket</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invoices.map((inv) => (
                <tr key={inv.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-blue-600">
                    <Link href={`/invoices/${inv.id}`} className="hover:underline">
                      {inv.invoice_number}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{inv.customer_name}</div>
                    <div className="text-xs text-slate-500">{inv.customer_email}</div>
                  </td>
                  <td className="px-4 py-3 text-right font-mono">
                    {inv.currency} {inv.amount}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{inv.due_date}</td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium">
                      {inv.effective_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs">{inv.overdue_days}d</td>
                  <td className="px-4 py-3 text-xs">{inv.aging_bucket}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
