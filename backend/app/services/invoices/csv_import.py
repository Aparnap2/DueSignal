"""CSV invoice ingestion, validation, normalization, and idempotency service."""

import csv
import hashlib
import io
import re
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.core import Customer, ImportBatch, Invoice
from app.models.enums import InvoiceStatus
from app.schemas.invoices import ImportRowError, InvoiceImportResponse
from app.services.audit.service import record_audit_event

REQUIRED_COLUMNS = {
    "invoice_number",
    "customer_name",
    "customer_email",
    "amount",
    "currency",
    "issue_date",
    "due_date",
}
ALLOWED_IMPORT_STATUSES = {
    InvoiceStatus.OPEN.value,
    InvoiceStatus.PAID.value,
    InvoiceStatus.DISPUTED.value,
    InvoiceStatus.CLOSED.value,
}


def _safe_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "upload.csv"


def _persist_upload(
    tenant_id: uuid.UUID, batch_id: uuid.UUID, filename: str, raw_bytes: bytes
) -> str:
    settings = get_settings()
    tenant_dir = Path(settings.upload_storage_dir) / str(tenant_id)
    tenant_dir.mkdir(parents=True, exist_ok=True)
    target = tenant_dir / f"{batch_id}_{_safe_filename(filename)}"
    target.write_bytes(raw_bytes)
    return str(target)


def _parse_amount_minor(raw_amount: str) -> int:
    cleaned = raw_amount.strip().replace(",", "")
    if not cleaned:
        raise ValueError("Amount is required")
    try:
        dec = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal amount: '{raw_amount}'") from exc
    if not dec.is_finite() or dec <= Decimal("0"):
        raise ValueError("Amount must be strictly greater than zero")
    quantized = dec.quantize(Decimal("0.01"))
    if quantized != dec and dec.as_tuple().exponent < -2:  # type: ignore[operator]
        raise ValueError(f"Amount has more than 2 decimal places: '{raw_amount}'")
    return int(quantized * 100)


def _parse_iso_date(raw_date: str, field_name: str) -> date:
    value = raw_date.strip()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name} (expected YYYY-MM-DD): '{raw_date}'") from exc


def import_invoices_csv(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    filename: str,
    raw_bytes: bytes,
) -> InvoiceImportResponse:
    """Validate, normalize, and idempotently import invoices from a CSV payload."""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported for invoice import",
        )
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV file is empty",
        )

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be valid UTF-8",
        ) from exc

    reader = csv.DictReader(io.StringIO(decoded))
    if reader.fieldnames is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file is missing a header row",
        )

    normalized_headers = {h.strip() for h in reader.fieldnames if h is not None}
    missing = sorted(REQUIRED_COLUMNS - normalized_headers)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required CSV columns: {', '.join(missing)}",
        )

    batch_id = uuid.uuid4()
    file_hash = hashlib.sha256(raw_bytes).hexdigest()
    storage_path = _persist_upload(tenant_id, batch_id, filename, raw_bytes)

    existing_numbers = set(
        db.scalars(select(Invoice.invoice_number).where(Invoice.tenant_id == tenant_id)).all()
    )
    customers_by_email: dict[str, Customer] = {
        c.email.lower(): c
        for c in db.scalars(select(Customer).where(Customer.tenant_id == tenant_id)).all()
    }

    seen_in_file: set[str] = set()
    errors: list[ImportRowError] = []
    total_rows = 0
    imported_count = 0
    skipped_duplicate_count = 0

    for row_idx, raw_row in enumerate(reader, start=2):
        row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k is not None}
        if not any(row.values()):
            continue
        total_rows += 1
        inv_num = row.get("invoice_number", "")

        try:
            if not inv_num:
                raise ValueError("invoice_number is required")

            if inv_num in existing_numbers or inv_num in seen_in_file:
                skipped_duplicate_count += 1
                continue

            cust_name = row.get("customer_name", "")
            cust_email = row.get("customer_email", "").lower()
            if not cust_name:
                raise ValueError("customer_name is required")
            if "@" not in cust_email or "." not in cust_email.split("@")[-1]:
                raise ValueError(f"Invalid customer_email: '{cust_email}'")

            amount_minor = _parse_amount_minor(row.get("amount", ""))
            currency = row.get("currency", "").upper()
            if len(currency) != 3 or not currency.isalpha():
                raise ValueError(f"Invalid 3-letter currency code: '{currency}'")

            issue_dt = _parse_iso_date(row.get("issue_date", ""), "issue_date")
            due_dt = _parse_iso_date(row.get("due_date", ""), "due_date")
            if due_dt < issue_dt:
                raise ValueError("due_date cannot be earlier than issue_date")

            raw_status = (
                row.get("status", InvoiceStatus.OPEN.value).upper() or InvoiceStatus.OPEN.value
            )
            if raw_status not in ALLOWED_IMPORT_STATUSES:
                raise ValueError(f"Unsupported invoice status: '{raw_status}'")

            customer = customers_by_email.get(cust_email)
            if customer is None:
                customer = Customer(
                    tenant_id=tenant_id,
                    external_ref=row.get("customer_external_ref") or None,
                    name=cust_name,
                    email=cust_email,
                )
                db.add(customer)
                db.flush()
                customers_by_email[cust_email] = customer

            invoice = Invoice(
                tenant_id=tenant_id,
                customer_id=customer.id,
                invoice_number=inv_num,
                amount_minor=amount_minor,
                currency=currency,
                issue_date=issue_dt,
                due_date=due_dt,
                status=raw_status,
            )
            db.add(invoice)
            seen_in_file.add(inv_num)
            imported_count += 1
        except ValueError as exc:
            errors.append(
                ImportRowError(
                    row_number=row_idx,
                    invoice_number=inv_num or None,
                    error=str(exc),
                )
            )

    batch = ImportBatch(
        id=batch_id,
        tenant_id=tenant_id,
        filename=_safe_filename(filename),
        file_hash=file_hash,
        storage_path=storage_path,
        total_rows=total_rows,
        imported_count=imported_count,
        skipped_duplicate_count=skipped_duplicate_count,
        error_count=len(errors),
    )
    db.add(batch)

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="import_batch",
        entity_id=str(batch_id),
        action="invoices.csv_imported",
        metadata={
            "filename": batch.filename,
            "file_hash": file_hash,
            "total_rows": total_rows,
            "imported_count": imported_count,
            "skipped_duplicate_count": skipped_duplicate_count,
            "error_count": len(errors),
        },
    )
    db.commit()

    return InvoiceImportResponse(
        batch_id=batch_id,
        filename=batch.filename,
        total_rows=total_rows,
        imported_count=imported_count,
        skipped_duplicate_count=skipped_duplicate_count,
        error_count=len(errors),
        errors=errors,
    )
