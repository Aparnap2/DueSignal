"use client";

import { FormEvent, useEffect, useState } from "react";
import { API_BASE_URL, DEFAULT_TENANT_ID, DEFAULT_USER_ROLE } from "@/lib/api";

export default function SettingsPage() {
  const [tenantId, setTenantId] = useState(DEFAULT_TENANT_ID);
  const [role, setRole] = useState(DEFAULT_USER_ROLE);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const t = window.localStorage.getItem("duesignal_tenant_id");
    const r = window.localStorage.getItem("duesignal_user_role");
    if (t) setTenantId(t);
    if (r) setRole(r);
  }, []);

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    window.localStorage.setItem("duesignal_tenant_id", tenantId.trim());
    window.localStorage.setItem("duesignal_user_role", role);
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Settings</h1>

      <form
        onSubmit={handleSave}
        className="max-w-xl space-y-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div>
          <label className="block text-sm font-medium text-slate-700">
            Active Tenant ID (Demo Isolation)
          </label>
          <input
            type="text"
            required
            value={tenantId}
            onChange={(e) => setTenantId(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2 font-mono text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">
            Active RBAC Role
          </label>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="operator">operator (Full workflow + approvals)</option>
            <option value="admin">admin (Full access)</option>
            <option value="viewer">viewer (Read-only, cannot approve/mutate)</option>
          </select>
        </div>

        <div className="text-xs text-slate-500">
          Backend API URL: <span className="font-mono">{API_BASE_URL}</span> · Delivery
          Mode: <span className="font-mono">simulated</span>
        </div>

        <button
          type="submit"
          className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white"
        >
          Save Settings
        </button>

        {saved && (
          <p className="text-xs font-medium text-emerald-700">
            Settings saved to browser storage.
          </p>
        )}
      </form>
    </div>
  );
}
