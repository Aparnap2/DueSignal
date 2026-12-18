export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export const DEFAULT_TENANT_ID = "00000000-0000-0000-0000-000000000001";
export const DEFAULT_USER_ROLE = "operator";

export function getClientHeaders(): Record<string, string> {
  if (typeof window === "undefined") {
    return {
      "X-Tenant-ID": DEFAULT_TENANT_ID,
      "X-User-Role": DEFAULT_USER_ROLE,
    };
  }
  const tenantId =
    window.localStorage.getItem("duesignal_tenant_id") || DEFAULT_TENANT_ID;
  const userRole =
    window.localStorage.getItem("duesignal_user_role") || DEFAULT_USER_ROLE;
  return {
    "X-Tenant-ID": tenantId,
    "X-User-Role": userRole,
  };
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  const clientHeaders = getClientHeaders();
  Object.entries(clientHeaders).forEach(([k, v]) => {
    if (!headers.has(k)) headers.set(k, v);
  });
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export interface AgingBucketSummary {
  bucket: string;
  count: number;
  total_amount: string;
}

export interface DashboardSummary {
  business_date: string;
  total_invoices: number;
  total_outstanding_amount: string;
  total_overdue_amount: string;
  overdue_invoice_count: number;
  disputed_invoice_count: number;
  open_promises_count: number;
  pending_email_review_count: number;
  pending_tasks_count: number;
  pending_draft_approvals_count: number;
  aging_buckets: AgingBucketSummary[];
}

export interface InvoiceItem {
  id: string;
  invoice_number: string;
  customer_id: string;
  customer_name: string;
  customer_email: string;
  amount: string;
  currency: string;
  issue_date: string;
  due_date: string;
  status: string;
  effective_status: string;
  overdue_days: number;
  aging_bucket: string;
  routine_reminder_eligible: boolean;
}

export interface InvoiceListResponse {
  items: InvoiceItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface InvoiceDetail extends InvoiceItem {
  created_at: string;
  updated_at: string;
  linked_emails: Array<Record<string, unknown>>;
  promises: Array<Record<string, unknown>>;
  disputes: Array<Record<string, unknown>>;
  follow_up_tasks: Array<Record<string, unknown>>;
  drafts: Array<Record<string, unknown>>;
}

export interface ImportRowError {
  row_number: number;
  invoice_number: string | null;
  error: string;
}

export interface InvoiceImportResult {
  batch_id: string;
  filename: string;
  total_rows: number;
  imported_count: number;
  skipped_duplicate_count: number;
  error_count: number;
  errors: ImportRowError[];
}

export interface ClassificationOutput {
  category: string;
  confidence: string;
  invoice_reference: string | null;
  payment_date: string | null;
  amount_mentioned: string | null;
  currency: string | null;
  evidence: string[];
  requires_human_review: boolean;
}

export interface EmailReviewItem {
  id: string;
  provider_message_id: string;
  sender: string;
  subject: string;
  body: string;
  received_at: string;
  review_status: string;
  classification: ClassificationOutput | null;
  linked_invoice_id: string | null;
  linked_invoice_number: string | null;
}

export interface PromiseItem {
  id: string;
  invoice_id: string;
  invoice_number: string;
  promised_date: string;
  promised_amount: string | null;
  status: string;
  is_past_due_promise: boolean;
  notes: string | null;
  confirmed_at: string | null;
  created_at: string;
}

export interface DisputeItem {
  id: string;
  invoice_id: string;
  invoice_number: string;
  category: string;
  description: string;
  status: string;
  resolution_notes: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface FollowUpTaskItem {
  id: string;
  invoice_id: string;
  invoice_number: string;
  action_type: string;
  reason: string;
  due_at: string;
  status: string;
  created_at: string;
}

export interface EmailDraftItem {
  id: string;
  invoice_id: string;
  invoice_number: string;
  recipient_email: string;
  subject: string;
  body: string;
  approval_status: string;
  approved_at: string | null;
  rejection_reason: string | null;
  simulated_sent_at: string | null;
  created_at: string;
}

export interface AuditEventItem {
  id: string;
  actor_id: string | null;
  entity_type: string;
  entity_id: string;
  action: string;
  metadata: Record<string, unknown>;
  created_at: string;
}
