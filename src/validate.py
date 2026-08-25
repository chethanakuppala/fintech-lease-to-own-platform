"""
Validation stage: checks every raw record against a set of hard rules and
splits each batch into (valid_rows, rejected_rows). Rejected rows keep every
original field plus a `reject_reason` column and are written to
data/rejected/ by the pipeline -- nothing invalid is silently dropped.

Rules enforced here map directly onto the defect types deliberately injected
by generate_data.py: duplicate IDs, missing foreign keys, invalid/negative
monetary amounts, unparseable dates, null risk scores, unknown categories,
and orphaned payments (a payment referencing a lease_id that doesn't exist).
"""

from datetime import datetime

VALID_APPROVAL_STATUSES = {"Approved", "Declined", "Pending"}
VALID_PAYMENT_STATUSES = {"On-Time", "Late", "Missed", "Partial"}


def _parse_date(value: str):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _parse_float(value: str):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def validate_customers(rows: list) -> tuple:
    valid, rejected = [], []
    seen_ids = set()
    for row in rows:
        cid = row.get("customer_id", "").strip()
        if not cid:
            rejected.append({**row, "reject_reason": "missing_customer_id"})
        elif cid in seen_ids:
            rejected.append({**row, "reject_reason": "duplicate_id"})
        else:
            seen_ids.add(cid)
            valid.append(row)
    return valid, rejected


def validate_retailers(rows: list) -> tuple:
    valid, rejected = [], []
    seen_ids = set()
    for row in rows:
        rid = row.get("retailer_id", "").strip()
        if not rid:
            rejected.append({**row, "reject_reason": "missing_retailer_id"})
        elif rid in seen_ids:
            rejected.append({**row, "reject_reason": "duplicate_id"})
        else:
            seen_ids.add(rid)
            valid.append(row)
    return valid, rejected


def validate_products(rows: list) -> tuple:
    valid, rejected = [], []
    seen_ids = set()
    for row in rows:
        pid = row.get("product_id", "").strip()
        price = _parse_float(row.get("avg_retail_price"))
        if not pid:
            rejected.append({**row, "reject_reason": "missing_product_id"})
        elif pid in seen_ids:
            rejected.append({**row, "reject_reason": "duplicate_id"})
        elif price is None or price <= 0:
            rejected.append({**row, "reject_reason": "invalid_price"})
        else:
            seen_ids.add(pid)
            valid.append(row)
    return valid, rejected


def validate_applications(rows: list, known_customer_ids: set, known_retailer_ids: set,
                           already_loaded_ids: set = None) -> tuple:
    """`already_loaded_ids` lets a rerun detect duplicates against IDs loaded
    in a *previous* run, not just within the current batch -- required for
    the pipeline to stay idempotent across incremental loads."""
    valid, rejected = [], []
    seen_ids = set(already_loaded_ids or set())

    for row in rows:
        app_id = (row.get("application_id") or "").strip()
        customer_id = (row.get("customer_id") or "").strip()
        retailer_id = (row.get("retailer_id") or "").strip()
        app_date = _parse_date(row.get("application_date"))
        purchase_amount = _parse_float(row.get("purchase_amount"))
        risk_score_raw = (row.get("risk_score") or "").strip()
        approval_status = (row.get("approval_status") or "").strip()

        reason = None
        if not app_id:
            reason = "missing_application_id"
        elif app_id in seen_ids:
            reason = "duplicate_id"
        elif not retailer_id:
            reason = "missing_retailer"
        elif retailer_id not in known_retailer_ids:
            reason = "unknown_retailer_fk"
        elif customer_id not in known_customer_ids:
            reason = "unknown_customer_fk"
        elif app_date is None:
            reason = "invalid_date"
        elif purchase_amount is None or purchase_amount <= 0:
            reason = "invalid_amount"
        elif risk_score_raw == "":
            reason = "null_risk_score"
        elif _parse_float(risk_score_raw) is None or not (0 <= _parse_float(risk_score_raw) <= 100):
            reason = "invalid_risk_score"
        elif approval_status not in VALID_APPROVAL_STATUSES:
            reason = "invalid_approval_status"

        if reason:
            rejected.append({**row, "reject_reason": reason})
        else:
            seen_ids.add(app_id)
            valid.append(row)

    return valid, rejected


def validate_risk_scores(rows: list, known_application_ids: set) -> tuple:
    valid, rejected = [], []
    for row in rows:
        app_id = (row.get("application_id") or "").strip()
        score = _parse_float(row.get("risk_score"))
        if not app_id or app_id not in known_application_ids:
            rejected.append({**row, "reject_reason": "unknown_application_fk"})
        elif score is None or not (0 <= score <= 100):
            rejected.append({**row, "reject_reason": "invalid_risk_score"})
        else:
            valid.append(row)
    return valid, rejected


def validate_leases(rows: list, known_application_ids: set) -> tuple:
    valid, rejected = [], []
    seen_ids = set()
    for row in rows:
        lease_id = (row.get("lease_id") or "").strip()
        app_id = (row.get("application_id") or "").strip()
        amount = _parse_float(row.get("lease_amount"))
        start = _parse_date(row.get("lease_start_date"))

        if not lease_id or lease_id in seen_ids:
            rejected.append({**row, "reject_reason": "duplicate_or_missing_id"})
        elif app_id not in known_application_ids:
            rejected.append({**row, "reject_reason": "unknown_application_fk"})
        elif amount is None or amount <= 0:
            rejected.append({**row, "reject_reason": "invalid_amount"})
        elif start is None:
            rejected.append({**row, "reject_reason": "invalid_date"})
        else:
            seen_ids.add(lease_id)
            valid.append(row)
    return valid, rejected


def validate_payments(rows: list, known_lease_ids: set) -> tuple:
    valid, rejected = [], []
    seen_ids = set()
    for row in rows:
        payment_id = (row.get("payment_id") or "").strip()
        lease_id = (row.get("lease_id") or "").strip()
        amount = _parse_float(row.get("payment_amount"))
        due_date = _parse_date(row.get("due_date"))
        status = (row.get("payment_status") or "").strip()

        reason = None
        if not payment_id:
            reason = "missing_payment_id"
        elif payment_id in seen_ids:
            reason = "duplicate_id"
        elif not lease_id or lease_id not in known_lease_ids:
            reason = "orphaned_payment_no_matching_lease"
        elif due_date is None:
            reason = "invalid_date"
        elif amount is None or amount < 0:
            reason = "invalid_amount"
        elif status not in VALID_PAYMENT_STATUSES:
            reason = "invalid_payment_status"

        if reason:
            rejected.append({**row, "reject_reason": reason})
        else:
            seen_ids.add(payment_id)
            valid.append(row)
    return valid, rejected
