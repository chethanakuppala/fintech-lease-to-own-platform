from datetime import date

import transform


def test_standardize_category_known_variants():
    assert transform.standardize_category("electronics") == "Electronics"
    assert transform.standardize_category("ELEC") == "Electronics"
    assert transform.standardize_category("Home Furnishings") == "Furniture"
    assert transform.standardize_category("tires-auto") == "Tires & Auto"


def test_standardize_category_unknown_returns_none():
    assert transform.standardize_category("misc") is None
    assert transform.standardize_category("UNKNOWN") is None
    assert transform.standardize_category("") is None
    assert transform.standardize_category(None) is None


def test_risk_band_boundaries():
    assert transform.risk_band(85) == "A"
    assert transform.risk_band(80) == "A"
    assert transform.risk_band(79) == "B"
    assert transform.risk_band(50) == "C"
    assert transform.risk_band(35) == "D"
    assert transform.risk_band(0) == "E"


def test_ticket_size_band():
    assert transform.ticket_size_band(200) == "Under $500"
    assert transform.ticket_size_band(999) == "$500-$999"
    assert transform.ticket_size_band(1999) == "$1,000-$1,999"
    assert transform.ticket_size_band(5000) == "$3,500+"


def test_transform_applications_standardizes_and_derives_fields():
    rows = [{
        "application_id": "APP-0000001", "customer_id": "CUST-000001", "retailer_id": "RET-0001",
        "product_id": "PRD-0001", "application_date": "2026-08-01", "product_category": "ELEC",
        "purchase_amount": "1200.50", "risk_score": "72", "approval_status": "Approved",
        "decision_reason": "", "application_channel": "Online",
    }]
    clean, quarantined = transform.transform_applications(rows, as_of=date(2026, 8, 25))
    assert len(quarantined) == 0
    assert clean[0]["product_category"] == "Electronics"
    assert clean[0]["risk_band"] == "B"
    assert clean[0]["days_since_application"] == 24
    assert clean[0]["ticket_size_band"] == "$1,000-$1,999"


def test_transform_applications_quarantines_unknown_category():
    rows = [{
        "application_id": "APP-0000002", "customer_id": "CUST-000001", "retailer_id": "RET-0001",
        "product_id": "PRD-0001", "application_date": "2026-08-01", "product_category": "???",
        "purchase_amount": "500", "risk_score": "50", "approval_status": "Approved",
        "decision_reason": "", "application_channel": "Online",
    }]
    clean, quarantined = transform.transform_applications(rows, as_of=date(2026, 8, 25))
    assert len(clean) == 0
    assert quarantined[0]["reject_reason"] == "unrecognized_product_category"


def test_transform_payments_flags_late_or_missed():
    rows = [
        {"payment_id": "PAY-1", "lease_id": "LSE-1", "payment_number": "1", "due_date": "2026-01-01",
         "paid_date": "2026-01-01", "payment_amount": "50", "payment_status": "On-Time", "days_past_due": "0"},
        {"payment_id": "PAY-2", "lease_id": "LSE-1", "payment_number": "2", "due_date": "2026-01-08",
         "paid_date": "", "payment_amount": "50", "payment_status": "Missed", "days_past_due": "10"},
    ]
    clean = transform.transform_payments(rows)
    assert clean[0]["is_late_or_missed"] is False
    assert clean[1]["is_late_or_missed"] is True
    assert clean[1]["paid_date"] is None
