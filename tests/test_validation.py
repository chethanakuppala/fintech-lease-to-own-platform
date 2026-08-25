import validate

KNOWN_CUSTOMERS = {"CUST-000001", "CUST-000002"}
KNOWN_RETAILERS = {"RET-0001", "RET-0002"}


def good_application(**overrides):
    row = {
        "application_id": "APP-0000001",
        "customer_id": "CUST-000001",
        "retailer_id": "RET-0001",
        "product_id": "PRD-0001",
        "application_date": "2026-01-15",
        "product_category": "Furniture",
        "purchase_amount": "1200.00",
        "risk_score": "72",
        "approval_status": "Approved",
        "decision_reason": "",
        "application_channel": "In-Store",
    }
    row.update(overrides)
    return row


def test_valid_application_passes():
    valid, rejected = validate.validate_applications([good_application()], KNOWN_CUSTOMERS, KNOWN_RETAILERS)
    assert len(valid) == 1
    assert len(rejected) == 0


def test_duplicate_application_id_rejected():
    rows = [good_application(), good_application()]
    valid, rejected = validate.validate_applications(rows, KNOWN_CUSTOMERS, KNOWN_RETAILERS)
    assert len(valid) == 1
    assert len(rejected) == 1
    assert rejected[0]["reject_reason"] == "duplicate_id"


def test_duplicate_against_already_loaded_ids_rejected():
    valid, rejected = validate.validate_applications(
        [good_application()], KNOWN_CUSTOMERS, KNOWN_RETAILERS, already_loaded_ids={"APP-0000001"}
    )
    assert len(valid) == 0
    assert rejected[0]["reject_reason"] == "duplicate_id"


def test_missing_retailer_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(retailer_id="")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert len(valid) == 0
    assert rejected[0]["reject_reason"] == "missing_retailer"


def test_unknown_retailer_fk_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(retailer_id="RET-9999")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "unknown_retailer_fk"


def test_negative_amount_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(purchase_amount="-500")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "invalid_amount"


def test_invalid_date_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(application_date="not-a-date")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "invalid_date"


def test_null_risk_score_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(risk_score="")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "null_risk_score"


def test_risk_score_out_of_range_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(risk_score="150")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "invalid_risk_score"


def test_invalid_approval_status_rejected():
    valid, rejected = validate.validate_applications(
        [good_application(approval_status="Maybe")], KNOWN_CUSTOMERS, KNOWN_RETAILERS
    )
    assert rejected[0]["reject_reason"] == "invalid_approval_status"


def test_payments_orphaned_lease_rejected():
    payment = {
        "payment_id": "PAY-00000001", "lease_id": "LSE-9999999", "payment_number": "1",
        "due_date": "2026-01-01", "paid_date": "2026-01-01", "payment_amount": "50.00",
        "payment_status": "On-Time", "days_past_due": "0",
    }
    valid, rejected = validate.validate_payments([payment], known_lease_ids={"LSE-0000001"})
    assert len(valid) == 0
    assert rejected[0]["reject_reason"] == "orphaned_payment_no_matching_lease"


def test_payments_negative_amount_rejected():
    payment = {
        "payment_id": "PAY-00000002", "lease_id": "LSE-0000001", "payment_number": "1",
        "due_date": "2026-01-01", "paid_date": "2026-01-01", "payment_amount": "-50.00",
        "payment_status": "On-Time", "days_past_due": "0",
    }
    valid, rejected = validate.validate_payments([payment], known_lease_ids={"LSE-0000001"})
    assert rejected[0]["reject_reason"] == "invalid_amount"


def test_payments_valid_passes():
    payment = {
        "payment_id": "PAY-00000003", "lease_id": "LSE-0000001", "payment_number": "1",
        "due_date": "2026-01-01", "paid_date": "2026-01-01", "payment_amount": "50.00",
        "payment_status": "On-Time", "days_past_due": "0",
    }
    valid, rejected = validate.validate_payments([payment], known_lease_ids={"LSE-0000001"})
    assert len(valid) == 1
    assert len(rejected) == 0


def test_customers_duplicate_rejected():
    rows = [{"customer_id": "CUST-000001"}, {"customer_id": "CUST-000001"}]
    valid, rejected = validate.validate_customers(rows)
    assert len(valid) == 1
    assert rejected[0]["reject_reason"] == "duplicate_id"
