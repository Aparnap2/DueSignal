"""Standalone demo script exercising the DueSignal synthetic workflow against a running API."""

import json
import os
from pathlib import Path

import httpx

API_BASE = os.getenv("DUESIGNAL_API_URL", "http://localhost:8000")
TENANT_ID = os.getenv("DUESIGNAL_TENANT_ID", "00000000-0000-0000-0000-000000000001")
FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def main() -> None:
    headers = {"X-Tenant-ID": TENANT_ID, "X-User-Role": "operator"}
    with httpx.Client(base_url=API_BASE, timeout=30.0) as client:
        health = client.get("/health")
        health.raise_for_status()
        print("Health:", health.json())

        csv_bytes = (FIXTURES / "invoices" / "demo_invoices.csv").read_bytes()
        imp = client.post(
            "/api/v1/invoices/import",
            headers=headers,
            files={"file": ("demo_invoices.csv", csv_bytes, "text/csv")},
        )
        imp.raise_for_status()
        print("Import:", imp.json())

        emails = json.loads((FIXTURES / "emails" / "demo_emails.json").read_text(encoding="utf-8"))
        for e in emails[:10]:
            r = client.post("/api/v1/emails/ingest", headers=headers, json=e)
            r.raise_for_status()
            eid = r.json()["id"]
            client.post(f"/api/v1/emails/{eid}/classify", headers=headers).raise_for_status()

        summary = client.get("/api/v1/dashboard/summary", headers=headers)
        summary.raise_for_status()
        print("Dashboard Summary:", json.dumps(summary.json(), indent=2))


if __name__ == "__main__":
    main()
