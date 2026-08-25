"""
Generates a synthetic lease-to-own dataset modeled on the shape of business
described by companies like Kafene: point-of-sale lease-to-own financing for
near-prime and subprime consumers, originated through retail partners.

SYNTHETIC DATA: every customer, retailer, application, lease, and payment
below is invented for this project. No real person, business, or financial
record is represented. The point of this repo is the data-engineering and
analytics-engineering PIPELINE (ingestion, validation, warehouse modeling,
datamarts), not a "discovered" empirical result about any real lender.

Writes raw, partitioned "landing zone" files that mimic an S3 layout:
  data/raw/customers/year=YYYY/month=MM/day=DD/customers.csv
  data/raw/retailers/year=YYYY/month=MM/day=DD/retailers.csv
  data/raw/products/year=YYYY/month=MM/day=DD/products.csv
  data/raw/applications/year=YYYY/month=MM/day=DD/applications.csv   (2 batches -> incremental load demo)
  data/raw/risk_scores/year=YYYY/month=MM/day=DD/risk_scores.csv
  data/raw/leases/year=YYYY/month=MM/day=DD/leases.csv
  data/raw/payments/year=YYYY/month=MM/day=DD/payments.csv           (2 batches)

Two application batches are written to two different landing dates so the
pipeline can demonstrate watermark-based incremental loading:
  Batch 1 ("Day 1"): 57,000 applications, application_date < 2026-08-24, lands 2026-08-24
  Batch 2 ("Day 2"):  3,000 applications, application_date >= 2026-08-24, lands 2026-08-25
Leases and payments are generated and landed per batch too, so a Day-1-only
pipeline run and a Day-2 incremental rerun each pick up a distinct slice.

About 1% of applications and 1% of payments are deliberately corrupted
(duplicate IDs, missing FKs, negative amounts, bad dates, unknown categories,
orphaned payments, null risk scores) so the ETL pipeline has real defects to
catch, quarantine, and report on.

Usage: python3 src/generate_data.py
"""

import csv
import os
import random
from datetime import date, timedelta

random.seed(42)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")

NUM_CUSTOMERS = 8_000
NUM_RETAILERS = 150
NUM_PRODUCTS = 65

BATCH1_N = 57_000
BATCH2_N = 3_000
TOTAL_APPLICATIONS = BATCH1_N + BATCH2_N

# real-world lease payment histories run for months, but we cap how many
# weekly payment rows we materialize per lease so the synthetic payments
# fact table stays in the tens-of-thousands, not millions, of rows
MAX_PAYMENT_WEEKS = 18

BATCH1_LAND_DATE = date(2026, 8, 24)
BATCH2_LAND_DATE = date(2026, 8, 25)
APP_DATE_START = date(2025, 3, 1)
APP_DATE_SPLIT = date(2026, 8, 24)   # everything before this -> batch 1
APP_DATE_END = date(2026, 8, 25)

# ---------------------------------------------------------------------------
# Reference pools
# ---------------------------------------------------------------------------
FIRST_NAMES = [
    "James", "Maria", "Robert", "Linda", "Michael", "Patricia", "David", "Jennifer",
    "William", "Elizabeth", "Richard", "Barbara", "Joseph", "Susan", "Thomas", "Jessica",
    "Charles", "Sarah", "Christopher", "Karen", "Daniel", "Nancy", "Anthony", "Lisa",
    "Mark", "Betty", "Paul", "Margaret", "Steven", "Sandra", "Andrew", "Ashley",
    "Kenneth", "Kimberly", "Joshua", "Emily", "Kevin", "Donna", "Brian", "Michelle",
    "George", "Dorothy", "Edward", "Carol", "Ronald", "Amanda", "Timothy", "Melissa",
    "Jason", "Deborah", "Jeffrey", "Stephanie", "Ryan", "Rebecca", "Jacob", "Laura",
    "Gary", "Sharon", "Nicholas", "Cynthia", "Eric", "Kathleen", "Jonathan", "Amy",
    "Stephen", "Angela", "Larry", "Shirley", "Justin", "Anna", "Scott", "Brenda",
    "Brandon", "Pamela", "Benjamin", "Emma", "Samuel", "Nicole", "Gregory", "Helen",
    "Jose", "Samantha", "Frank", "Katherine", "Raymond", "Christine", "Alexander", "Debra",
    "Patrick", "Rachel", "Jack", "Carolyn", "Dennis", "Janet", "Jerry", "Maria",
    "Tyler", "Julia", "Aaron", "Heather",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker",
    "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
    "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker",
    "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris", "Morales", "Murphy",
    "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", "Peterson", "Bailey",
    "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson",
]
US_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL",
    "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT",
    "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]
# Lease-to-own applicant base skews near-prime / subprime -- limited access to
# traditional credit is the reason LTO financing exists as a product.
CREDIT_TIERS = ["Prime", "Near-Prime", "Subprime", "Deep-Subprime"]
CREDIT_TIER_WEIGHTS = [0.08, 0.22, 0.42, 0.28]

PRODUCT_CATEGORIES = {
    "Furniture": ["Sofa", "Sectional", "Dining Set", "Bedroom Set", "Recliner", "Coffee Table"],
    "Electronics": ["55in TV", "65in TV", "Soundbar", "Gaming Console", "Home Theater System"],
    "Appliances": ["Refrigerator", "Washer & Dryer Set", "Range", "Chest Freezer", "Dishwasher"],
    "Mattresses & Bedding": ["Queen Mattress", "King Mattress", "Adjustable Base", "Mattress Set"],
    "Tires & Auto": ["Tire Set (4)", "Alloy Wheel Set", "Car Battery", "Brake Service"],
    "Computers & Laptops": ["Laptop", "Desktop PC", "Tablet", "Monitor Bundle"],
    "Jewelry": ["Engagement Ring", "Wedding Band Set", "Diamond Pendant", "Watch"],
    "Home Fitness": ["Treadmill", "Elliptical", "Home Gym", "Exercise Bike"],
}
# Raw/messy category strings as they'd actually arrive from different retailer
# POS integrations -- this is the reason the ETL layer standardizes categories.
CATEGORY_RAW_VARIANTS = {
    "Furniture": ["Furniture", "furniture", "FURNITURE", "Home Furnishings"],
    "Electronics": ["Electronics", "electronics", "Consumer Electronics", "ELEC"],
    "Appliances": ["Appliances", "appliances", "Home Appliances", "APPL"],
    "Mattresses & Bedding": ["Mattresses & Bedding", "Mattress", "mattresses", "Bedding"],
    "Tires & Auto": ["Tires & Auto", "Tires", "Auto", "tires-auto"],
    "Computers & Laptops": ["Computers & Laptops", "Computers", "computers", "PC & Laptops"],
    "Jewelry": ["Jewelry", "jewelry", "Fine Jewelry"],
    "Home Fitness": ["Home Fitness", "Fitness", "home fitness", "Fitness Equipment"],
}
US_REGIONS = ["Northeast", "Midwest", "South", "West"]
RETAILER_NAME_PARTS = [
    "Value", "Prime", "Metro", "Family", "Discount", "Star", "Home", "City",
    "National", "Coastal", "Summit", "Liberty", "Heritage", "Frontier", "Pioneer",
    "Crossroads", "Union", "Capitol", "Lakeside", "Riverside",
]
RETAILER_SUFFIXES = {
    "Furniture": ["Furniture", "Furniture & Mattress", "Home Furnishings"],
    "Electronics": ["Electronics", "TV & Appliance", "Electronics Outlet"],
    "Appliances": ["Appliance Center", "Appliance Outlet", "Home Appliance"],
    "Mattresses & Bedding": ["Mattress Co.", "Sleep Center", "Mattress Outlet"],
    "Tires & Auto": ["Tire & Auto", "Auto Center", "Tire Outlet"],
    "Computers & Laptops": ["Computers", "Electronics & PC", "Tech Outlet"],
    "Jewelry": ["Jewelers", "Fine Jewelry", "Jewelry & Gifts"],
    "Home Fitness": ["Fitness Equipment", "Home Fitness", "Fitness Outlet"],
}

APPLICATION_CHANNELS = ["In-Store", "Online", "Mobile"]

random.seed(42)


def rand_date(start: date, end: date) -> date:
    span = (end - start).days
    return start + timedelta(days=random.randint(0, max(span, 0)))


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def partition_path(table: str, land_date: date) -> str:
    p = os.path.join(
        RAW_DIR, table,
        f"year={land_date.year}", f"month={land_date.month:02d}", f"day={land_date.day:02d}",
    )
    ensure_dir(p)
    return p


def write_csv(path: str, filename: str, fieldnames: list, rows: list) -> None:
    full = os.path.join(path, filename)
    with open(full, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"  wrote {len(rows):>7,} rows -> {os.path.relpath(full, BASE_DIR)}")


# ---------------------------------------------------------------------------
# Dimension: customers
# ---------------------------------------------------------------------------
def gen_customers():
    rows = []
    for i in range(1, NUM_CUSTOMERS + 1):
        tier = random.choices(CREDIT_TIERS, weights=CREDIT_TIER_WEIGHTS)[0]
        rows.append({
            "customer_id": f"CUST-{i:06d}",
            "first_name": random.choice(FIRST_NAMES),
            "last_name": random.choice(LAST_NAMES),
            "email_domain": random.choice(["gmail.com", "yahoo.com", "outlook.com", "icloud.com", "aol.com"]),
            "state": random.choice(US_STATES),
            "credit_tier": tier,
            "signup_date": rand_date(date(2023, 1, 1), date(2026, 8, 25)).isoformat(),
        })
    return rows


# ---------------------------------------------------------------------------
# Dimension: retailers
# ---------------------------------------------------------------------------
def gen_retailers():
    rows = []
    categories = list(PRODUCT_CATEGORIES.keys())
    for i in range(1, NUM_RETAILERS + 1):
        cat = categories[(i - 1) % len(categories)]
        name = f"{random.choice(RETAILER_NAME_PARTS)} {random.choice(RETAILER_SUFFIXES[cat])}"
        # a per-retailer "quality" factor drives systematic approval-rate
        # differences downstream (used by application generation)
        quality = round(random.uniform(-0.15, 0.15), 4)
        rows.append({
            "retailer_id": f"RET-{i:04d}",
            "retailer_name": name,
            "primary_category": cat,
            "region": random.choice(US_REGIONS),
            "onboarded_date": rand_date(date(2022, 1, 1), date(2026, 6, 1)).isoformat(),
            "_quality_factor": quality,  # internal only, stripped before CSV write
        })
    return rows


# ---------------------------------------------------------------------------
# Dimension: products
# ---------------------------------------------------------------------------
def gen_products():
    rows = []
    pid = 1
    price_bands = {
        "Furniture": (600, 3200), "Electronics": (300, 2200), "Appliances": (500, 2800),
        "Mattresses & Bedding": (400, 2500), "Tires & Auto": (250, 1400),
        "Computers & Laptops": (350, 2600), "Jewelry": (500, 6000), "Home Fitness": (400, 2800),
    }
    for cat, names in PRODUCT_CATEGORIES.items():
        lo, hi = price_bands[cat]
        for name in names:
            for variant in range(1, 3):  # 2 SKUs per product name
                rows.append({
                    "product_id": f"PRD-{pid:04d}",
                    "product_category": cat,
                    "product_name": f"{name} - Model {variant}",
                    "avg_retail_price": round(random.uniform(lo, hi), 2),
                })
                pid += 1
    return rows


def risk_band(score):
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    if score >= 35:
        return "D"
    return "E"


TIER_SCORE_CENTER = {"Prime": 82, "Near-Prime": 68, "Subprime": 50, "Deep-Subprime": 32}


def gen_score(tier):
    center = TIER_SCORE_CENTER[tier]
    score = int(round(random.gauss(center, 9)))
    return max(1, min(99, score))


# ---------------------------------------------------------------------------
# Fact: applications + risk_scores (+ deliberate defects)
# ---------------------------------------------------------------------------
def gen_applications_batch(start_id, n, date_lo, date_hi, land_date, customers, retailers, products, defect_rate):
    apps, risk_rows = [], []
    n_defects = int(n * defect_rate)
    defect_idxs = set(random.sample(range(n), n_defects)) if n_defects else set()

    # spread defect *types* roughly evenly across the defect slots
    defect_types = (
        ["duplicate_id"] * int(n_defects * 0.34)
        + ["missing_retailer"] * int(n_defects * 0.23)
        + ["invalid_amount"] * int(n_defects * 0.16)
        + ["invalid_date"] * int(n_defects * 0.14)
        + ["null_risk_score"] * int(n_defects * 0.08)
    )
    while len(defect_types) < n_defects:
        defect_types.append("unknown_category")
    random.shuffle(defect_types)
    defect_map = dict(zip(defect_idxs, defect_types))

    prev_app_id = None
    for i in range(n):
        app_num = start_id + i
        app_id = f"APP-{app_num:07d}"
        cust = random.choice(customers)
        retailer = random.choice(retailers)
        cat = retailer["primary_category"]
        cat_products = [p for p in products if p["product_category"] == cat]
        product = random.choice(cat_products)

        app_date = rand_date(date_lo, date_hi)
        purchase_amount = round(random.gauss(product["avg_retail_price"], product["avg_retail_price"] * 0.12), 2)
        purchase_amount = max(75.0, purchase_amount)

        score = gen_score(cust["credit_tier"])
        # approval odds: base on score + retailer quality factor + ticket size penalty
        size_penalty = max(0.0, (purchase_amount - 1500) / 8000)
        approve_prob = min(0.97, max(0.02, (score / 100) + retailer["_quality_factor"] - size_penalty))
        approved = random.random() < approve_prob
        if not approved:
            status = "Declined"
            decision_reason = random.choice([
                "Risk score below threshold", "Insufficient income verification",
                "Recent delinquency on file", "Debt-to-income too high", "Purchase amount exceeds limit",
            ])
        else:
            status = random.choices(["Approved", "Pending"], weights=[0.94, 0.06])[0]
            decision_reason = "" if status == "Approved" else "Manual review"

        raw_category = random.choice(CATEGORY_RAW_VARIANTS[cat])

        row = {
            "application_id": app_id,
            "customer_id": cust["customer_id"],
            "retailer_id": retailer["retailer_id"],
            "product_id": product["product_id"],
            "application_date": app_date.isoformat(),
            "product_category": raw_category,
            "purchase_amount": purchase_amount,
            "risk_score": score,
            "approval_status": status,
            "decision_reason": decision_reason,
            "application_channel": random.choice(APPLICATION_CHANNELS),
        }

        defect = defect_map.get(i)
        if defect == "duplicate_id" and prev_app_id:
            row["application_id"] = prev_app_id  # collide with previous row's id
        elif defect == "missing_retailer":
            row["retailer_id"] = ""
        elif defect == "invalid_amount":
            row["purchase_amount"] = round(-abs(purchase_amount), 2)
        elif defect == "invalid_date":
            row["application_date"] = random.choice(["2026-13-40", "not-a-date", "", "0000-00-00"])
        elif defect == "null_risk_score":
            row["risk_score"] = ""
        elif defect == "unknown_category":
            row["product_category"] = random.choice(["misc", "UNKNOWN", "N/A", "???"])

        apps.append(row)
        prev_app_id = row["application_id"]

        risk_rows.append({
            "risk_score_id": f"RSK-{app_num:07d}",
            "application_id": app_id,
            "customer_id": cust["customer_id"],
            "risk_score": score,
            "risk_band": risk_band(score),
            "score_date": app_date.isoformat(),
            "model_version": "ltoscore-v2.3",
        })

    path = partition_path("applications", land_date)
    write_csv(path, "applications.csv", list(apps[0].keys()), apps)
    rpath = partition_path("risk_scores", land_date)
    write_csv(rpath, "risk_scores.csv", list(risk_rows[0].keys()), risk_rows)
    return apps


LEASE_TERM_WEEKS = [52, 78, 104]


def gen_leases_and_payments(applications, customers_by_id, lease_num_start=1, payment_num_start=1):
    leases, payments = [], []
    lease_num, payment_num = lease_num_start, payment_num_start
    today = date(2026, 8, 25)

    approved_apps = [a for a in applications if a["approval_status"] == "Approved" and a["retailer_id"]]
    for app in approved_apps:
        # not every approved application converts to a funded lease
        if random.random() > 0.55:
            continue
        try:
            purchase_amount = float(app["purchase_amount"])
        except ValueError:
            continue
        if purchase_amount <= 0:
            continue

        cust = customers_by_id.get(app["customer_id"])
        tier = cust["credit_tier"] if cust else "Subprime"
        markup = random.uniform(1.6, 2.1)  # LTO cash-price markup over 90-day/full-term payout
        lease_amount = round(purchase_amount * markup, 2)
        term_weeks = random.choice(LEASE_TERM_WEEKS)
        weekly_payment = round(lease_amount / term_weeks, 2)

        try:
            app_date = date.fromisoformat(app["application_date"])
        except ValueError:
            continue
        start_date = app_date + timedelta(days=random.randint(0, 3))
        if start_date > today:
            continue

        true_weeks_elapsed = max(0, (today - start_date).days // 7)
        # only the most recent MAX_PAYMENT_WEEKS of payment history are
        # materialized as rows, to keep the payments fact table a
        # reasonable size; lease status still reflects true tenure below
        weeks_elapsed = min(term_weeks, true_weeks_elapsed, MAX_PAYMENT_WEEKS)

        # delinquency propensity by credit tier -> feeds the risk/delinquency story
        miss_prob = {"Prime": 0.03, "Near-Prime": 0.07, "Subprime": 0.14, "Deep-Subprime": 0.23}[tier]

        missed_streak = 0
        max_missed_streak = 0
        total_missed = 0
        lease_id = f"LSE-{lease_num:07d}"

        for w in range(1, weeks_elapsed + 1):
            due_date = start_date + timedelta(weeks=w)
            pay_id = f"PAY-{payment_num:08d}"
            roll = random.random()
            if roll < miss_prob:
                pstatus, paid_date, dpd = "Missed", "", (today - due_date).days
                missed_streak += 1
                total_missed += 1
            elif roll < miss_prob + 0.08:
                late_days = random.randint(1, 21)
                paid = due_date + timedelta(days=late_days)
                pstatus, paid_date, dpd = "Late", paid.isoformat(), late_days
                missed_streak = 0
            else:
                pstatus, paid_date, dpd = "On-Time", due_date.isoformat(), 0
                missed_streak = 0
            max_missed_streak = max(max_missed_streak, missed_streak)

            payments.append({
                "payment_id": pay_id,
                "lease_id": lease_id,
                "payment_number": w,
                "due_date": due_date.isoformat(),
                "paid_date": paid_date,
                "payment_amount": weekly_payment,
                "payment_status": pstatus,
                "days_past_due": dpd,
            })
            payment_num += 1

        if max_missed_streak >= 4 or total_missed >= 8:
            lease_status = "Charged-Off"
        elif true_weeks_elapsed >= term_weeks:
            lease_status = "Completed"
        elif random.random() < 0.02:
            lease_status = "Returned"
        else:
            lease_status = "Active"

        leases.append({
            "lease_id": lease_id,
            "application_id": app["application_id"],
            "customer_id": app["customer_id"],
            "retailer_id": app["retailer_id"],
            "product_category": app["product_category"],
            "lease_amount": lease_amount,
            "lease_start_date": start_date.isoformat(),
            "lease_term_weeks": term_weeks,
            "weekly_payment_amount": weekly_payment,
            "lease_status": lease_status,
            "days_past_due": (today - due_date).days if missed_streak and lease_status != "Completed" else 0,
        })
        lease_num += 1

    # inject ~1% orphaned / malformed payments on top of the organic set
    n_defects = int(len(payments) * 0.01)
    for _ in range(n_defects):
        kind = random.choice(["orphan_lease", "negative_amount", "bad_date"])
        pay_id = f"PAY-{payment_num:08d}"
        payment_num += 1
        base = {
            "payment_id": pay_id,
            "lease_id": f"LSE-{random.randint(9_000_000, 9_999_999):07d}",  # doesn't exist
            "payment_number": random.randint(1, 20),
            "due_date": rand_date(date(2025, 3, 1), today).isoformat(),
            "paid_date": "",
            "payment_amount": round(random.uniform(20, 400), 2),
            "payment_status": "Missed",
            "days_past_due": random.randint(1, 90),
        }
        if kind == "negative_amount" and leases:
            real_lease = random.choice(leases)
            base["lease_id"] = real_lease["lease_id"]
            base["payment_amount"] = -abs(base["payment_amount"])
            base["payment_status"] = "On-Time"
            base["paid_date"] = base["due_date"]
        elif kind == "bad_date" and leases:
            real_lease = random.choice(leases)
            base["lease_id"] = real_lease["lease_id"]
            base["due_date"] = random.choice(["2026-02-30", "13/40/2026", ""])
        payments.append(base)

    return leases, payments, lease_num, payment_num


def main():
    print("Generating synthetic lease-to-own dataset...\n")

    print("Dimensions:")
    customers = gen_customers()
    write_csv(partition_path("customers", BATCH1_LAND_DATE), "customers.csv", list(customers[0].keys()), customers)

    retailers = gen_retailers()
    retailer_public_fields = [k for k in retailers[0].keys() if not k.startswith("_")]
    write_csv(partition_path("retailers", BATCH1_LAND_DATE), "retailers.csv", retailer_public_fields,
              [{k: r[k] for k in retailer_public_fields} for r in retailers])

    products = gen_products()
    write_csv(partition_path("products", BATCH1_LAND_DATE), "products.csv", list(products[0].keys()), products)

    customers_by_id = {c["customer_id"]: c for c in customers}

    print("\nApplications + risk scores (batch 1 -- lands", BATCH1_LAND_DATE.isoformat(), "):")
    batch1 = gen_applications_batch(
        1, BATCH1_N, APP_DATE_START, APP_DATE_SPLIT - timedelta(days=1), BATCH1_LAND_DATE,
        customers, retailers, products, defect_rate=0.011,
    )

    print("\nApplications + risk scores (batch 2 -- lands", BATCH2_LAND_DATE.isoformat(), ", incremental):")
    batch2 = gen_applications_batch(
        BATCH1_N + 1, BATCH2_N, APP_DATE_SPLIT, APP_DATE_END, BATCH2_LAND_DATE,
        customers, retailers, products, defect_rate=0.009,
    )

    all_apps = batch1 + batch2

    # Leases/payments are generated and landed per batch, so the two
    # pipeline runs in the incremental-load demo each pick up a distinct
    # slice -- exactly what a real "Day 1 backfill, Day 2 incremental drop"
    # looks like on the wire.
    print("\nLeases + payments (batch 1 -- lands", BATCH1_LAND_DATE.isoformat(), "):")
    leases1, payments1, next_lease_num, next_payment_num = gen_leases_and_payments(batch1, customers_by_id)
    write_csv(partition_path("leases", BATCH1_LAND_DATE), "leases.csv", list(leases1[0].keys()), leases1)
    write_csv(partition_path("payments", BATCH1_LAND_DATE), "payments.csv", list(payments1[0].keys()), payments1)

    print("\nLeases + payments (batch 2 -- lands", BATCH2_LAND_DATE.isoformat(), ", incremental):")
    leases2, payments2, _, _ = gen_leases_and_payments(
        batch2, customers_by_id, lease_num_start=next_lease_num, payment_num_start=next_payment_num,
    )
    if leases2:
        write_csv(partition_path("leases", BATCH2_LAND_DATE), "leases.csv", list(leases2[0].keys()), leases2)
    if payments2:
        write_csv(partition_path("payments", BATCH2_LAND_DATE), "payments.csv", list(payments2[0].keys()), payments2)

    leases, payments = leases1 + leases2, payments1 + payments2
    total_records = (
        len(customers) + len(retailers) + len(products) + len(all_apps)
        + len(all_apps) + len(leases) + len(payments)
    )
    print(f"\nDone. {total_records:,} total records generated across 7 tables.")
    print(f"  applications: {len(all_apps):,}  (batch 1: {len(batch1):,}, batch 2: {len(batch2):,})")
    print(f"  leases:       {len(leases):,}  (batch 1: {len(leases1):,}, batch 2: {len(leases2):,})")
    print(f"  payments:     {len(payments):,}  (batch 1: {len(payments1):,}, batch 2: {len(payments2):,})")


if __name__ == "__main__":
    main()
