"""Generate deterministic synthetic invoices, emails, and evaluation labels for DueSignal."""

import csv
import json
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = BASE_DIR / "fixtures"
BASE_DATE = date(2026, 12, 18)


def generate_invoices() -> list[dict[str, str]]:
    """Generate 100 synthetic invoices across 30 B2B agency customers."""
    customers = [
        (f"CUST-{i:03d}", f"Agency Client {i:02d} LLC", f"ap@client{i:02d}.synthetic.test")
        for i in range(1, 31)
    ]

    rows: list[dict[str, str]] = []
    for idx in range(1, 101):
        ext_ref, cust_name, cust_email = customers[(idx - 1) % len(customers)]
        inv_num = f"INV-{1000 + idx}"
        amount = f"{(1200 + (idx * 137) % 8500):.2f}"

        if idx <= 25:
            status = "PAID"
            due_dt = BASE_DATE - timedelta(days=10 + idx)
        elif idx <= 45:
            status = "OPEN"
            due_dt = BASE_DATE + timedelta(days=5 + (idx % 20))
        elif idx <= 65:
            status = "OPEN"
            due_dt = BASE_DATE - timedelta(days=1 + (idx % 29))  # 1-30
        elif idx <= 80:
            status = "OPEN"
            due_dt = BASE_DATE - timedelta(days=31 + (idx % 29))  # 31-60
        elif idx <= 90:
            status = "OPEN"
            due_dt = BASE_DATE - timedelta(days=61 + (idx % 29))  # 61-90
        elif idx <= 96:
            status = "OPEN"
            due_dt = BASE_DATE - timedelta(days=95 + idx)  # 90+
        else:
            status = "DISPUTED"
            due_dt = BASE_DATE - timedelta(days=20 + idx)

        issue_dt = due_dt - timedelta(days=30)
        rows.append(
            {
                "invoice_number": inv_num,
                "customer_external_ref": ext_ref,
                "customer_name": cust_name,
                "customer_email": cust_email,
                "amount": amount,
                "currency": "USD",
                "issue_date": issue_dt.isoformat(),
                "due_date": due_dt.isoformat(),
                "status": status,
            }
        )

    out_path = FIXTURES_DIR / "invoices" / "demo_invoices.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def generate_emails() -> None:
    """Generate 65 synthetic email threads + expected evaluation labels."""
    templates = [
        ("PROMISE_TO_PAY", "Re: {inv}", "We expect to pay {inv} on 2026-12-29 via ACH.", True),
        ("PAYMENT_REPORTED", "Payment sent for {inv}", "We already paid {inv} by wire yesterday.", True),
        ("INVOICE_NOT_RECEIVED", "Missing {inv}", "We never received {inv}. Please resend invoice.", True),
        ("PO_REQUEST", "PO required for {inv}", "We need a PO number on {inv} before AP can release it.", True),
        ("AMOUNT_DISPUTE", "Dispute on {inv}", "We dispute {inv} due to an incorrect amount of $450.00.", True),
        ("PARTIAL_PAYMENT", "Partial payment {inv}", "We sent a partial payment of $500.00 toward {inv}.", True),
        ("PAYMENT_STATUS_QUERY", "Status of {inv}", "Can you confirm receipt for {inv}?", True),
        ("UNCERTAIN", "Following up", "Not sure who is handling this, checking with our controller.", False),
        ("OTHER", "Holiday hours", "Our office will be closed next Friday for the holiday.", False),
    ]

    emails: list[dict[str, str]] = []
    labels: list[dict[str, object]] = []

    for i in range(1, 61):
        cat, subj_t, body_t, has_ref = templates[(i - 1) % len(templates)]
        inv_num = f"INV-{1045 + (i % 50)}"
        cust_idx = ((i - 1) % 30) + 1
        msg_id = f"syn-msg-{i:03d}"
        subj = subj_t.format(inv=inv_num)
        body = body_t.format(inv=inv_num)
        emails.append(
            {
                "provider_message_id": msg_id,
                "sender": f"ap@client{cust_idx:02d}.synthetic.test",
                "subject": subj,
                "body": body,
                "received_at": f"2026-12-18T{(i % 23):02d}:15:00+00:00",
            }
        )
        labels.append(
            {
                "provider_message_id": msg_id,
                "expected_category": cat,
                "expected_invoice_reference": inv_num if has_ref else None,
            }
        )

    # Add 3 conflicting reference cases and 2 duplicate message cases
    for j in range(1, 4):
        msg_id = f"syn-conflict-{j:02d}"
        emails.append(
            {
                "provider_message_id": msg_id,
                "sender": "ap@client01.synthetic.test",
                "subject": f"Re: INV-1046 and INV-1047",
                "body": "We will pay INV-1046 this week and are checking INV-1047.",
                "received_at": "2026-12-18T14:00:00+00:00",
            }
        )
        labels.append(
            {
                "provider_message_id": msg_id,
                "expected_category": "PROMISE_TO_PAY",
                "expected_invoice_reference": None,
                "expected_ambiguous": True,
            }
        )

    # 2 duplicate message IDs
    emails.append(emails[0].copy())
    emails.append(emails[1].copy())

    emails_path = FIXTURES_DIR / "emails" / "demo_emails.json"
    emails_path.parent.mkdir(parents=True, exist_ok=True)
    emails_path.write_text(json.dumps(emails, indent=2), encoding="utf-8")

    labels_path = FIXTURES_DIR / "expected" / "email_eval_labels.json"
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    labels_path.write_text(json.dumps(labels, indent=2), encoding="utf-8")


if __name__ == "__main__":
    inv_rows = generate_invoices()
    generate_emails()
    print(f"Generated {len(inv_rows)} synthetic invoices and 65 synthetic email records.")
