"""
Transform stage: runs on rows that already passed validate.py. Standardizes
messy category strings (different retailer POS integrations send category
labels in different casing/wording), coerces types, and computes derived
fields used downstream by the warehouse and datamart SQL.
"""

from datetime import date, datetime

# Canonical category <- every raw variant seen across retailer feeds.
CATEGORY_MAP = {
    "furniture": "Furniture", "home furnishings": "Furniture",
    "electronics": "Electronics", "consumer electronics": "Electronics", "elec": "Electronics",
    "appliances": "Appliances", "home appliances": "Appliances", "appl": "Appliances",
    "mattresses & bedding": "Mattresses & Bedding", "mattress": "Mattresses & Bedding",
    "mattresses": "Mattresses & Bedding", "bedding": "Mattresses & Bedding",
    "tires & auto": "Tires & Auto", "tires": "Tires & Auto", "auto": "Tires & Auto",
    "tires-auto": "Tires & Auto",
    "computers & laptops": "Computers & Laptops", "computers": "Computers & Laptops",
    "pc & laptops": "Computers & Laptops",
    "jewelry": "Jewelry", "fine jewelry": "Jewelry",
    "home fitness": "Home Fitness", "fitness": "Home Fitness", "fitness equipment": "Home Fitness",
}


def standardize_category(raw: str):
    """Returns the canonical category, or None if it can't be mapped (e.g.
    'misc', 'UNKNOWN', '???') -- callers quarantine the None case."""
    if not raw:
        return None
    return CATEGORY_MAP.get(raw.strip().lower())


def risk_band(score: float) -> str:
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    if score >= 35:
        return "D"
    return "E"


def transform_applications(rows: list, as_of: date) -> tuple:
    """Standardizes category, computes derived fields. Rows whose category
    can't be standardized are quarantined here (a 'clean' step defect, as
    distinct from the hard validation-rule rejects in validate.py) and
    returned as the second element."""
    clean, quarantined = [], []
    for row in rows:
        category = standardize_category(row.get("product_category"))
        if category is None:
            quarantined.append({**row, "reject_reason": "unrecognized_product_category"})
            continue

        app_date = datetime.strptime(row["application_date"], "%Y-%m-%d").date()
        score = float(row["risk_score"])
        purchase_amount = float(row["purchase_amount"])

        clean.append({
            "application_id": row["application_id"],
            "customer_id": row["customer_id"],
            "retailer_id": row["retailer_id"],
            "product_id": row.get("product_id", ""),
            "application_date": app_date.isoformat(),
            "product_category": category,
            "purchase_amount": round(purchase_amount, 2),
            "risk_score": score,
            "risk_band": risk_band(score),
            "approval_status": row["approval_status"],
            "decision_reason": row.get("decision_reason", ""),
            "application_channel": row.get("application_channel", ""),
            "days_since_application": (as_of - app_date).days,
            "ticket_size_band": ticket_size_band(purchase_amount),
        })
    return clean, quarantined


def ticket_size_band(amount: float) -> str:
    if amount < 500:
        return "Under $500"
    if amount < 1000:
        return "$500-$999"
    if amount < 2000:
        return "$1,000-$1,999"
    if amount < 3500:
        return "$2,000-$3,499"
    return "$3,500+"


def transform_leases(rows: list) -> list:
    clean = []
    for row in rows:
        category = standardize_category(row.get("product_category")) or row.get("product_category", "Unknown")
        clean.append({
            "lease_id": row["lease_id"],
            "application_id": row["application_id"],
            "customer_id": row["customer_id"],
            "retailer_id": row["retailer_id"],
            "product_category": category,
            "lease_amount": round(float(row["lease_amount"]), 2),
            "lease_start_date": row["lease_start_date"],
            "lease_term_weeks": int(row["lease_term_weeks"]),
            "weekly_payment_amount": round(float(row["weekly_payment_amount"]), 2),
            "lease_status": row["lease_status"],
            "is_delinquent_or_charged_off": row["lease_status"] == "Charged-Off",
        })
    return clean


def transform_payments(rows: list) -> list:
    clean = []
    for row in rows:
        amount = float(row["payment_amount"])
        clean.append({
            "payment_id": row["payment_id"],
            "lease_id": row["lease_id"],
            "payment_number": int(row["payment_number"]),
            "due_date": row["due_date"],
            "paid_date": row.get("paid_date") or None,
            "payment_amount": round(amount, 2),
            "payment_status": row["payment_status"],
            "days_past_due": int(float(row.get("days_past_due") or 0)),
            "is_late_or_missed": row["payment_status"] in ("Late", "Missed", "Partial"),
        })
    return clean


def transform_risk_scores(rows: list) -> list:
    clean = []
    for row in rows:
        score = float(row["risk_score"])
        clean.append({
            "risk_score_id": row["risk_score_id"],
            "application_id": row["application_id"],
            "customer_id": row["customer_id"],
            "risk_score": score,
            "risk_band": risk_band(score),
            "score_date": row["score_date"],
            "model_version": row["model_version"],
        })
    return clean
