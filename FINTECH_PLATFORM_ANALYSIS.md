# Fintech Lease-to-Own Data Platform — Findings

Written analysis from a real run of this pipeline against the synthetic
dataset (`src/generate_data.py`, seed 42 — fully reproducible). All figures
below come from `dashboard_data.json` / the `MARTS.*` tables, not from the
raw generator inputs, so they reflect the data as it actually landed in the
warehouse after validation and cleaning.

> **Synthetic data.** No real lender, retailer, or consumer is represented.
> The applicant base is modeled to skew near-prime/subprime (8% Prime / 22%
> Near-Prime / 42% Subprime / 28% Deep-Subprime), consistent with why
> lease-to-own financing exists as a product category, and jewelry is
> deliberately the highest-ticket category to produce a realistic
> approval-rate/ticket-size relationship. The point is the analysis method,
> not a claim about any real company's book of business.

## Dataset summary

| | |
|---|---:|
| Applications | 59,359 (loaded, post-validation) |
| Approvals | 24,634 (41.5%) |
| Funded leases | 13,221 |
| Lease volume | $37.26M |
| Scheduled payments | 204,330 |
| Payments collected | $7.99M (partial — leases cap at 18 weeks of materialized payment history; see `generate_data.py`) |
| Retail partners | 150, across 8 product categories, 4 US regions |

## 1. Which retailers have the highest approval rates?

| Retailer | Category | Approval rate | Applications |
|---|---|---:|---:|
| Liberty Sleep Center | Mattresses & Bedding | 62.7% | 370 |
| Pioneer Auto Center | Tires & Auto | 62.4% | 372 |
| Star Tire & Auto | Tires & Auto | 60.0% | 402 |
| Summit TV & Appliance | Electronics | 59.4% | 387 |
| Frontier Tire Outlet | Tires & Auto | 59.3% | 427 |

...and the other end of the same ranking:

| Retailer | Category | Approval rate | Applications |
|---|---|---:|---:|
| Heritage Jewelry & Gifts | Jewelry | 10.7% | 385 |
| Metro Jewelers | Jewelry | 10.6% | 415 |
| Prime Fine Jewelry | Jewelry | 9.4% | 393 |
| Metro Fine Jewelry | Jewelry | 6.2% | 402 |
| Coastal Jewelry & Gifts | Jewelry | 4.8% | 393 |

**Driver:** approval odds fall as purchase amount rises (underwriting
penalizes ticket size above ~$1,500), and jewelry's average purchase amount
(~$3,000+, several multiples of tires/auto or mattresses) puts nearly every
jewelry application into the highest-penalty band. This isn't a jewelry-retailer
quality problem — it's a ticket-size effect visible across every category:
tire/auto and mattress retailers cluster at the top of the ranking precisely
because their tickets are smaller. A real underwriting team would want this
broken out (as it is in `MART_RETAILER_PERFORMANCE`) before concluding
anything about retailer-level risk, since category and ticket size confound
the raw retailer ranking.

## 2. Which customer/risk segments generate the most delinquencies?

| Risk band | Applications | Approval rate | Leases | Default rate | Delinquency rate |
|---|---:|---:|---:|---:|---:|
| A (best) | 4,234 | 73.6% | 1,698 | 0.00% | 12.4% |
| B | 10,076 | 59.7% | 3,244 | 0.06% | 15.1% |
| C | 16,691 | 46.1% | 4,083 | 0.51% | 20.1% |
| D | 17,249 | 32.4% | 3,006 | 2.13% | 24.9% |
| E (worst) | 11,109 | 20.0% | 1,190 | 3.53% | 29.9% |

The gradient is monotonic and steep in both directions: band-E leases charge
off at roughly **60x** the rate of band-A leases (3.53% vs 0.00%), and
band-E payment delinquency runs 2.4x band-A's. Band D+E together account for
28,358 of 59,359 applications (47.8%) but would be expected to generate the
large majority of dollar losses if this were a real servicing book, since
both default *rate* and *volume* skew toward the bottom two bands. This is
the strongest single signal in the dataset for where a collections/risk team
should focus.

## 3. How does lease performance vary by product category?

| Category | Leases | Lease volume | Avg. lease amount | Default rate | Delinquency rate |
|---|---:|---:|---:|---:|---:|
| Furniture | 1,738 | $6.06M | $3,486 | 1.27% | 20.0% |
| Mattresses & Bedding | 1,838 | $5.41M | $2,942 | 0.87% | 19.6% |
| Appliances | 1,611 | $5.33M | $3,306 | 0.81% | 19.6% |
| Home Fitness | 1,756 | $4.66M | $2,654 | 1.25% | 20.0% |
| Jewelry | 534 | $4.37M | $8,177 | 0.75% | 18.2% |
| Computers & Laptops | 1,892 | $4.00M | $2,114 | 0.95% | 20.6% |
| Electronics | 1,871 | $3.97M | $2,123 | 0.86% | 19.8% |
| Tires & Auto | 1,981 | $3.47M | $1,750 | 0.91% | 20.1% |

Jewelry is the outlier on every axis: fewest leases (534, a third of the
next-smallest category) but the highest average ticket by a wide margin
($8,177 vs. $1,750-$3,486 elsewhere) — a direct downstream consequence of
its low approval rate in section 1. Furniture and Home Fitness run the
highest default rates (~1.25-1.27%) despite mid-range ticket sizes, which
doesn't track ticket size the way approval rate does — worth a deeper look
in a real book (is it a fulfillment/first-payment-default issue specific to
those categories, or applicant-mix?). Delinquency rate is comparatively flat
across categories (18.2%-20.6%) — category is a weak predictor of *whether*
a payment slips, but a much stronger one for *ticket size* and *charge-off
severity in dollars*.

## 4. What is the default/delinquency rate?

- **Lease default (charge-off) rate: 0.98%** of the 13,221 funded leases
  (129 leases) — a lease is charged off when it accumulates 4+ consecutive
  missed payments or 8+ total missed payments (see
  `generate_data.py::gen_leases_and_payments`).
- **Payment delinquency rate: 19.88%** of the 204,330 scheduled weekly
  payments were late or missed. Delinquency is far more common than
  default, as expected — most late-or-missed payments get caught up before
  a lease is actually charged off.

## 5. What percentage of approved applications convert to leases?

**53.67%** — of the 24,634 approved applications, 13,221 converted into a
funded lease. The other 46.3% represent approved-but-unfunded applicants:
customers who received a credit decision but never completed checkout with
the retailer (didn't pick up the item, chose a different payment method,
abandoned the transaction, etc.). This is the funnel stage with the single
largest drop-off after underwriting itself, and — unlike the approval
decision — it's not a credit-risk lever at all, which makes it a natural
target for retailer point-of-sale / checkout-experience investigation rather
than underwriting policy changes.

## Data quality: defects found and root causes

3,672 of 348,143 records (1.05%) were quarantined by the pipeline before
reaching the warehouse. Every rejected row is written to
`data/rejected/<table>/run_<id>.csv` with its original fields plus a
`reject_reason` — nothing is silently dropped.

| Defect | Count | Root cause (as modeled) | Corrective action |
|---|---:|---|---|
| Orphaned payment (no matching lease) | 995 | A payment record referencing a `lease_id` that doesn't exist in the leases feed — e.g. the servicing system emitted a payment event before (or without) the corresponding lease-origination event landing | Enforce a hard FK check at load (`validate.py::validate_payments`); if this recurred in production, the fix is a sequencing/ordering guarantee between the lease-origination and payment-servicing source systems, or a short quarantine-and-retry window before hard-rejecting |
| Invalid date | 806 | Malformed date strings from the source feed (`"2026-13-40"`, `"not-a-date"`, empty strings) — consistent with a POS integration sending free-text or a different date format than expected | `validate.py` rejects anything that doesn't parse as `YYYY-MM-DD`; the corrective action for a real integration would be a source-side schema contract (or a format-normalization step per retailer POS vendor, since date format is often vendor-specific) |
| Invalid/negative amount | 740 | Negative purchase/lease/payment amounts — plausible root causes include a sign-flip bug in a source system's refund/adjustment logic, or a decimal/currency parsing error upstream | Reject at validation; in production, negative amounts on a *payment* specifically might legitimately mean "refund" and deserve a separate code path rather than rejection — worth a follow-up with the source system owner before assuming it's always bad data |
| Unknown application FK | 674 | A `risk_scores` or `leases` row referencing an `application_id` that failed application-level validation (e.g. the application itself had a bad date or duplicate ID) — a cascading effect, not an independent defect | This is expected and correct behavior: downstream tables should fail closed when their parent record is invalid, rather than loading an orphaned risk score or lease |
| Duplicate ID | 219 | Same `application_id` appearing twice in a batch — consistent with an at-least-once delivery guarantee on the source feed (a common integration pattern that trades duplicate risk for zero data loss) | `validate.py` keeps the first occurrence and rejects the rest within a batch, *and* checks against IDs already loaded in prior runs — so a retried batch delivery doesn't silently double-load |
| Missing retailer FK | 149 | Blank `retailer_id` on an application — consistent with a required field not being enforced at the point-of-sale integration layer | Reject and quarantine; flag to the retailer-onboarding/integration team if a specific retailer's feed is over-represented in this bucket (checkable via `data/rejected/applications/*.csv`) |
| Null risk score | 52 | Missing risk score at decision time — the credit-decision engine call may have failed, timed out, or the application was manually reviewed | Reject rather than default to a placeholder score, since silently imputing a risk score on a credit decision is exactly the kind of shortcut that causes real financial-services incidents |
| Unrecognized product category | 37 | Category strings that don't match any known canonical category or raw variant (`"misc"`, `"UNKNOWN"`, `"???"`) after the standardization pass in `transform.py` | Quarantine rather than guess; in production this is the signal that `transform.py::CATEGORY_MAP` needs a new entry for a legitimate new category, vs. truly bad data — the quarantine file is exactly where you'd go to tell the difference |

## Resume bullets (filled in from this run)

> Engineered an end-to-end ETL pipeline moving 348,143 synthetic fintech
> records from an S3 raw landing zone through Python-based validation/
> transformation into a Snowflake warehouse (RAW → STAGING → ANALYTICS)
> using Python and SQL, verified end-to-end against a live AWS S3 bucket and
> Snowflake account, in addition to a local DuckDB engine for zero-cost dev/CI.
>
> Improved modeled data quality to a 98.95% load-success rate by implementing
> automated validation and reconciliation controls that identified and
> quarantined 3,672 duplicate, missing, and referential-integrity defects
> across 8 defect categories before warehouse loading — with every reject
> traceable to a root cause and corrective action.
>
> Developed Snowflake fact/dimension models and 5 analytical datamarts
> (risk, retailer, revenue, executive summary, data quality) powering a
> 4-page Power BI-style dashboard across 348,143 records.
>
> Automated pipeline quality checks through GitHub Actions CI/CD and pytest,
> executing 24 tests on every code change to validate transformation logic,
> validation rules, and reconciliation/idempotency invariants — plus a CI
> data-quality gate that fails the build if load success drops below 95%.
