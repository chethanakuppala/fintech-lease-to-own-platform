"""
Builds dashboard.html from dashboard_data.json (written by src/export_marts.py,
which reads the MARTS.* tables out of warehouse.duckdb). A self-contained,
4-tab dashboard standing in for the Power BI report described in
POWERBI_BUILD_GUIDE.md -- open dashboard.html directly in a browser.

Usage:
    python3 src/generate_data.py
    python3 src/pipeline.py
    python3 src/export_marts.py
    python3 build_dashboard.py
Reads:  dashboard_data.json
Writes: dashboard.html
"""

import json

with open("dashboard_data.json") as f:
    D = json.load(f)

SUMMARY = D["executive_summary"]
RISK = D["risk_performance"]
RETAILERS = D["retailer_performance"]
REVENUE = D["revenue_performance"]
MONTHLY = D["monthly_trend"]
DQ = D["data_quality"]

# Palette: dataviz skill reference instance (references/palette.md).
SERIES_1_LIGHT, SERIES_1_DARK = "#2a78d6", "#3987e5"      # blue -- primary metric
SERIES_2_LIGHT, SERIES_2_DARK = "#eb6834", "#d95926"      # orange -- secondary metric
GOOD_LIGHT, GOOD_DARK = "#0ca30c", "#0ca30c"
WARNING_LIGHT, WARNING_DARK = "#fab219", "#fab219"
CRITICAL_LIGHT, CRITICAL_DARK = "#d03b3b", "#d03b3b"
# ordinal blue ramp (risk_band A -> E, best -> worst) -- lightest step clears
# the 2:1 ordinal floor per the skill's ordinal-ramp rule
RISK_RAMP_LIGHT = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"]
RISK_RAMP_DARK = ["#86b6ef", "#5598e7", "#3987e5", "#1c5cab", "#104281"]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def money(x, dp=0):
    if x is None:
        return "-"
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x):,.{dp}f}"


def moneyk(x):
    return f"${x/1e3:,.0f}K" if abs(x) < 1e6 else f"${x/1e6:,.2f}M"


def pct(x, dp=1):
    return f"{x:.{dp}f}%" if x is not None else "-"


def num(x):
    return f"{x:,.0f}"


def tile(label, value, sub):
    return f"""
      <div class="tile">
        <div class="tile-label">{esc(label)}</div>
        <div class="tile-value">{esc(value)}</div>
        <div class="tile-sub">{esc(sub)}</div>
      </div>"""


def plain_bar_row(label, value, max_val, color="var(--series-1)", sub="", fmt=None, tip_val=None):
    fmt = fmt or (lambda v: f"{v:,.2f}")
    width = max(value / max_val * 100, 0.8) if max_val else 0.8
    sub_html = f'<span class="row-sub">{esc(sub)}</span>' if sub else ""
    tv = tip_val if tip_val is not None else value
    return f"""
        <div class="row" tabindex="0" data-tip="{esc(label)} — {esc(fmt(tv))}{(' · ' + esc(sub)) if sub else ''}">
          <div class="row-label">{esc(label)}</div>
          <div class="row-track">
            <div class="row-fill" style="width:{width:.2f}%;background:{color}"></div>
          </div>
          <div class="row-value">{fmt(tv)}{sub_html}</div>
        </div>"""


def card(title, note, body, id_=""):
    id_attr = f' id="{id_}"' if id_ else ""
    return f"""
      <section class="card"{id_attr}>
        <h2>{esc(title)}</h2>
        <p class="note">{esc(note)}</p>
        {body}
      </section>"""


def table(caption, headers, rows):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><caption>{esc(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# ===========================================================================
# TAB 1: Executive Overview
# ===========================================================================
exec_tiles = "".join([
    tile("Applications", num(SUMMARY["applications"]), "credit decisions in the warehouse"),
    tile("Approval rate", pct(SUMMARY["approval_rate_pct"]), f"{num(SUMMARY['approvals'])} approved"),
    tile("Approved → lease conversion", pct(SUMMARY["approved_to_lease_conversion_pct"]),
         f"{num(SUMMARY['leases'])} funded leases"),
    tile("Lease volume", moneyk(SUMMARY["lease_volume"]), "total funded lease amount"),
    tile("Default rate", pct(SUMMARY["default_rate_pct"]), f"{num(SUMMARY['charged_off_leases'])} charged-off leases"),
    tile("Delinquency rate", pct(SUMMARY["delinquency_rate_pct"]), f"of {num(SUMMARY['payments'])} scheduled payments"),
])

# funnel: applications -> approvals -> leases
funnel_stages = [
    ("Applications", SUMMARY["applications"]),
    ("Approved", SUMMARY["approvals"]),
    ("Funded leases", SUMMARY["leases"]),
]
funnel_max = funnel_stages[0][1]
funnel_rows = "".join(
    plain_bar_row(label, val, funnel_max, color="var(--series-1)",
                  sub=pct(100 * val / funnel_max), fmt=num)
    for label, val in funnel_stages
)

# monthly trend line chart: applications vs approvals
W, HGT = 900, 300
PAD_L, PAD_R, PAD_T, PAD_B = 56, 16, 16, 34
n = len(MONTHLY)
app_vals = [m["applications"] for m in MONTHLY]
appr_vals = [m["approvals"] for m in MONTHLY]
lo, hi = 0, max(app_vals) * 1.15


def hx(i):
    return PAD_L + i * (W - PAD_L - PAD_R) / (n - 1)


def hy(v):
    return PAD_T + (hi - v) / (hi - lo) * (HGT - PAD_T - PAD_B)


app_points = " ".join(f"{hx(i):.1f},{hy(v):.1f}" for i, v in enumerate(app_vals))
appr_points = " ".join(f"{hx(i):.1f},{hy(v):.1f}" for i, v in enumerate(appr_vals))
gridlines, ticks = "", ""
for g in range(4):
    v = lo + (hi - lo) * g / 3
    y = hy(v)
    gridlines += f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{W-PAD_R}" y2="{y:.1f}" class="grid"/>'
    ticks += f'<text x="{PAD_L-8}" y="{y+4:.1f}" class="tick" text-anchor="end">{num(v)}</text>'
xlabels, hits = "", ""
for i, m in enumerate(MONTHLY):
    x = hx(i)
    if i % 2 == 0:
        xlabels += f'<text x="{x:.1f}" y="{HGT-14}" class="tick" text-anchor="middle">{m["year_month"][2:]}</text>'
    hits += (f'<rect x="{x-14:.1f}" y="{PAD_T}" width="28" height="{HGT-PAD_T-PAD_B}" class="hit" data-x="{x:.1f}" '
             f'data-tip="{m["year_month"]} — {num(m["applications"])} applications, {num(m["approvals"])} approved"/>')
trend_chart = f"""
        <svg viewBox="0 0 {W} {HGT}" class="linechart" role="img"
             aria-label="Monthly applications and approvals trend">
          {gridlines}
          <line x1="{PAD_L}" y1="{HGT-PAD_B}" x2="{W-PAD_R}" y2="{HGT-PAD_B}" class="axis"/>
          {ticks}{xlabels}
          <polyline points="{app_points}" class="series"/>
          <polyline points="{appr_points}" class="series-2"/>
          <line class="crosshair" x1="0" y1="{PAD_T}" x2="0" y2="{HGT-PAD_B}" style="opacity:0"/>
          {hits}
        </svg>
        <div class="legend-row">
          <span class="legend-item"><span class="swatch" style="background:var(--series-1)"></span>Applications</span>
          <span class="legend-item"><span class="swatch" style="background:var(--series-2)"></span>Approved</span>
        </div>"""

tab1 = f"""
    <div class="tiles">{exec_tiles}</div>
    {card("Application → approval → funded-lease funnel", "Of every approved application, " + pct(SUMMARY['approved_to_lease_conversion_pct']) + " converts into a funded lease -- the rest are approved but the customer never completes checkout with the retailer.", f'<div class="bars">{funnel_rows}</div>')}
    {card("Monthly volume trend", "Applications and approvals by month, March 2025 through August 2026 (the last bar is a partial month -- the incremental batch cuts off mid-day 2026-08-25).", trend_chart)}
"""

# ===========================================================================
# TAB 2: Risk
# ===========================================================================
risk_tiles = "".join([
    tile("Risk bands", "A - E", "5-tier internal underwriting score"),
    tile("Best-band approval rate", pct(RISK[0]["approval_rate_pct"]), f"band {RISK[0]['risk_band']}"),
    tile("Worst-band approval rate", pct(RISK[-1]["approval_rate_pct"]), f"band {RISK[-1]['risk_band']}"),
    tile("Worst-band delinquency", pct(RISK[-1]["delinquency_rate_pct"]), f"band {RISK[-1]['risk_band']} vs {pct(RISK[0]['delinquency_rate_pct'])} in band {RISK[0]['risk_band']}"),
])

approval_max = max(r["approval_rate_pct"] for r in RISK)
approval_rows = "".join(
    plain_bar_row(f"Band {r['risk_band']}", r["approval_rate_pct"], approval_max,
                  color=f"var(--risk-{r['risk_band']})", sub=f"{num(r['applications'])} applications",
                  fmt=pct)
    for r in RISK
)

delinq_max = max(r["delinquency_rate_pct"] for r in RISK)
delinq_rows = "".join(
    plain_bar_row(f"Band {r['risk_band']}", r["delinquency_rate_pct"], delinq_max,
                  color=f"var(--risk-{r['risk_band']})", sub=f"{num(r['payments'])} scheduled payments",
                  fmt=pct)
    for r in RISK
)

default_max = max(r["default_rate_pct"] for r in RISK) or 1
default_rows = "".join(
    plain_bar_row(f"Band {r['risk_band']}", r["default_rate_pct"], default_max,
                  color=f"var(--risk-{r['risk_band']})", sub=f"{num(r['charged_off_leases'])} of {num(r['leases'])} leases charged off",
                  fmt=pct)
    for r in RISK
)

risk_table_rows = [
    [r["risk_band"], num(r["applications"]), pct(r["approval_rate_pct"]), f"{r['avg_risk_score']:.1f}",
     num(r["leases"]), moneyk(r["lease_volume"]), pct(r["default_rate_pct"]), pct(r["delinquency_rate_pct"])]
    for r in RISK
]

tab2 = f"""
    <div class="tiles">{risk_tiles}</div>
    <div class="grid-2">
      {card("Approval rate by risk band", "Underwriting approves the large majority of band-A applicants and only a fifth of band-E -- the score is doing real work.", f'<div class="bars">{approval_rows}</div>')}
      {card("Payment delinquency rate by risk band", "Share of scheduled weekly payments that were late or missed, by the risk band assigned at origination.", f'<div class="bars">{delinq_rows}</div>')}
    </div>
    {card("Lease default (charge-off) rate by risk band", "Share of funded leases that were ultimately charged off. Band E leases default roughly 3.5x more often than band A.", f'<div class="bars">{default_rows}</div>')}
    {card("Risk band detail", "Every figure behind the charts above.", table("Risk band performance", ["Band", "Applications", "Approval rate", "Avg score", "Leases", "Lease volume", "Default rate", "Delinquency rate"], risk_table_rows))}
"""

# ===========================================================================
# TAB 3: Retailers
# ===========================================================================
ret_sorted = sorted(RETAILERS, key=lambda r: r["approval_rate_pct"] or 0, reverse=True)
top_approval = ret_sorted[:12]
bottom_approval = ret_sorted[-6:]

ret_by_volume = sorted(RETAILERS, key=lambda r: r["lease_volume"] or 0, reverse=True)[:12]

retailer_tiles = "".join([
    tile("Retailers", num(len(RETAILERS)), "active retail partners"),
    tile("Top approval rate", pct(top_approval[0]["approval_rate_pct"]), top_approval[0]["retailer_name"]),
    tile("Lowest approval rate", pct(ret_sorted[-1]["approval_rate_pct"] or 0), ret_sorted[-1]["retailer_name"]),
    tile("Largest by lease volume", moneyk(ret_by_volume[0]["lease_volume"]), ret_by_volume[0]["retailer_name"]),
])

top_approval_rows = "".join(
    plain_bar_row(f"{r['retailer_name']}", r["approval_rate_pct"], top_approval[0]["approval_rate_pct"],
                  color="var(--series-1)", sub=f"{r['primary_category']} · {num(r['applications'])} applications", fmt=pct)
    for r in top_approval
)
bottom_approval_rows = "".join(
    plain_bar_row(f"{r['retailer_name']}", r["approval_rate_pct"] or 0, top_approval[0]["approval_rate_pct"],
                  color="var(--critical)", sub=f"{r['primary_category']} · {num(r['applications'])} applications", fmt=pct)
    for r in bottom_approval
)
volume_rows = "".join(
    plain_bar_row(f"{r['retailer_name']}", r["lease_volume"], ret_by_volume[0]["lease_volume"],
                  color="var(--series-2)", sub=f"{num(r['leases'])} leases · {pct(r['approved_to_lease_conversion_pct'])} conversion", fmt=moneyk)
    for r in ret_by_volume
)

all_retailer_rows = [
    [r["retailer_name"], r["primary_category"], r["region"], num(r["applications"]), pct(r["approval_rate_pct"]),
     num(r["leases"]), moneyk(r["lease_volume"]), pct(r["approved_to_lease_conversion_pct"] or 0),
     pct(r["default_rate_pct"] or 0), pct(r["delinquency_rate_pct"] or 0)]
    for r in ret_sorted
]

tab3 = f"""
    <div class="tiles">{retailer_tiles}</div>
    <div class="grid-2">
      {card("Highest approval rate (top 12)", "Which retailers have the highest approval rates? Retailer-level applicant mix and average risk score drive most of the spread.", f'<div class="bars">{top_approval_rows}</div>')}
      {card("Lowest approval rate (bottom 6)", "The other end of the same ranking.", f'<div class="bars">{bottom_approval_rows}</div>')}
    </div>
    {card("Largest retailers by funded lease volume", "Top 12 retail partners by total dollar lease volume.", f'<div class="bars">{volume_rows}</div>')}
    <section class="card">
      <h2>All retailers</h2>
      <p class="note">Every retailer partner, ranked by approval rate.</p>
      <details><summary>Show all {len(RETAILERS)} retailers</summary>
        {table("Retailer performance", ["Retailer", "Category", "Region", "Applications", "Approval rate", "Leases", "Lease volume", "Conversion", "Default rate", "Delinquency rate"], all_retailer_rows)}
      </details>
    </section>
"""

# ===========================================================================
# TAB 4: Data Quality
# ===========================================================================
by_table = {r["table_name"]: r for r in DQ["by_table"]}
total_extracted = sum(r["extracted"] for r in DQ["by_table"])
total_loaded = sum(r["loaded"] for r in DQ["by_table"])
total_rejected = sum(r["rejected"] for r in DQ["by_table"])
success_rate = 100 * total_loaded / total_extracted if total_extracted else 0

dq_tiles = "".join([
    tile("Records extracted", num(total_extracted), "across 2 pipeline runs (Day 1 backfill + Day 2 incremental)"),
    tile("Loaded to warehouse", num(total_loaded), pct(success_rate) + " pipeline success rate"),
    tile("Quarantined", num(total_rejected), pct(100 * total_rejected / total_extracted) + " of records"),
    tile("Pipeline runs logged", num(len(DQ["run_history"])), "each fully reconciled: loaded + rejected = extracted"),
])

table_order = ["customers", "retailers", "products", "applications", "risk_scores", "leases", "payments"]
dq_table_max = max(r["extracted"] for r in DQ["by_table"])
dq_table_rows_bars = "".join(
    plain_bar_row(t, by_table[t]["extracted"], dq_table_max, color="var(--series-1)",
                  sub=f"{num(by_table[t]['loaded'])} loaded · {num(by_table[t]['rejected'])} rejected", fmt=num)
    for t in table_order if t in by_table
)

reason_max = max(r["n"] for r in DQ["by_reason"]) if DQ["by_reason"] else 1
reason_rows = "".join(
    plain_bar_row(r["reject_reason"].replace("_", " "), r["n"], reason_max, color="var(--critical)", fmt=num)
    for r in DQ["by_reason"]
)

run_rows = [
    [r["run_id"], r["run_timestamp"][:19], num(r["extracted"]), num(r["loaded"]), num(r["rejected"]),
     pct(100 * r["loaded"] / r["extracted"]) if r["extracted"] else "-"]
    for r in DQ["run_history"]
]

dq_by_table_rows = [
    [t, num(by_table[t]["extracted"]), num(by_table[t]["loaded"]), num(by_table[t]["rejected"]),
     pct(100 * by_table[t]["loaded"] / by_table[t]["extracted"]) if by_table[t]["extracted"] else "-"]
    for t in table_order if t in by_table
]

tab4 = f"""
    <div class="tiles">{dq_tiles}</div>
    {card("Records processed by table", "Every raw record extracted from the S3-style landing zone, by table. Bar length is records extracted; loaded/rejected counts in the tooltip and sub-label.", f'<div class="bars">{dq_table_rows_bars}</div>')}
    <div class="grid-2">
      {card("Quarantined records by defect type", "The Python validate/transform stages catch these before they ever reach the warehouse. Every rejected row is written to data/rejected/ with a reject_reason column, never silently dropped.", f'<div class="bars">{reason_rows}</div>')}
      {card("Pipeline run history", "Each run is independently reconciled -- loaded + rejected always equals extracted -- and watermark-driven, so a rerun against unchanged data extracts zero new records.", table("Run history", ["Run ID", "Timestamp (UTC)", "Extracted", "Loaded", "Rejected", "Success rate"], run_rows))}
    </div>
    {card("Data quality detail by table", "Every figure behind the chart above.", table("Records by table", ["Table", "Extracted", "Loaded", "Rejected", "Success rate"], dq_by_table_rows))}
"""

# ===========================================================================
# Assemble
# ===========================================================================
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fintech Lease-to-Own Data Platform — Dashboard</title>
<style>
:root {{
  color-scheme: light;
  --page: #f9f9f7;
  --surface-1: #fcfcfb;
  --text-primary: #0b0b0b;
  --text-secondary: #52514e;
  --muted: #898781;
  --grid: #e1e0d9;
  --axis: #c3c2b7;
  --border: rgba(11,11,11,0.10);
  --track: rgba(11,11,11,0.05);
  --series-1: {SERIES_1_LIGHT};
  --series-2: {SERIES_2_LIGHT};
  --good: {GOOD_LIGHT};
  --warning: {WARNING_LIGHT};
  --critical: {CRITICAL_LIGHT};
  --risk-A: {RISK_RAMP_LIGHT[0]};
  --risk-B: {RISK_RAMP_LIGHT[1]};
  --risk-C: {RISK_RAMP_LIGHT[2]};
  --risk-D: {RISK_RAMP_LIGHT[3]};
  --risk-E: {RISK_RAMP_LIGHT[4]};
}}
@media (prefers-color-scheme: dark) {{
  :root:where(:not([data-theme="light"])) {{
    color-scheme: dark;
    --page: #0d0d0d;
    --surface-1: #1a1a19;
    --text-primary: #ffffff;
    --text-secondary: #c3c2b7;
    --muted: #898781;
    --grid: #2c2c2a;
    --axis: #383835;
    --border: rgba(255,255,255,0.10);
    --track: rgba(255,255,255,0.07);
    --series-1: {SERIES_1_DARK};
    --series-2: {SERIES_2_DARK};
    --good: {GOOD_DARK};
    --warning: {WARNING_DARK};
    --critical: {CRITICAL_DARK};
    --risk-A: {RISK_RAMP_DARK[0]};
    --risk-B: {RISK_RAMP_DARK[1]};
    --risk-C: {RISK_RAMP_DARK[2]};
    --risk-D: {RISK_RAMP_DARK[3]};
    --risk-E: {RISK_RAMP_DARK[4]};
  }}
}}
:root[data-theme="dark"] {{
  color-scheme: dark;
  --page: #0d0d0d;
  --surface-1: #1a1a19;
  --text-primary: #ffffff;
  --text-secondary: #c3c2b7;
  --muted: #898781;
  --grid: #2c2c2a;
  --axis: #383835;
  --border: rgba(255,255,255,0.10);
  --track: rgba(255,255,255,0.07);
  --series-1: {SERIES_1_DARK};
  --series-2: {SERIES_2_DARK};
  --good: {GOOD_DARK};
  --warning: {WARNING_DARK};
  --critical: {CRITICAL_DARK};
  --risk-A: {RISK_RAMP_DARK[0]};
  --risk-B: {RISK_RAMP_DARK[1]};
  --risk-C: {RISK_RAMP_DARK[2]};
  --risk-D: {RISK_RAMP_DARK[3]};
  --risk-E: {RISK_RAMP_DARK[4]};
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 32px 20px 56px;
  background: var(--page); color: var(--text-primary);
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  font-size: 14px; line-height: 1.5;
}}
.wrap {{ max-width: 1160px; margin: 0 auto; }}
header {{ margin-bottom: 20px; }}
h1 {{ font-size: 23px; margin: 0 0 6px; letter-spacing: -0.01em; }}
.sub {{ color: var(--text-secondary); margin: 0; max-width: 90ch; }}
.banner {{
  margin: 16px 0 0; padding: 10px 14px; border-radius: 8px;
  border: 1px solid var(--border); background: var(--surface-1);
  color: var(--text-secondary); font-size: 13px;
}}
.tabbar {{ display: flex; gap: 4px; margin: 22px 0 20px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }}
.tab-btn {{
  appearance: none; border: none; background: transparent; color: var(--text-secondary);
  font: inherit; font-size: 13.5px; font-weight: 600; padding: 10px 16px; cursor: pointer;
  border-bottom: 2px solid transparent; margin-bottom: -1px;
}}
.tab-btn:hover {{ color: var(--text-primary); }}
.tab-btn.active {{ color: var(--series-1); border-bottom-color: var(--series-1); }}
.tab-panel {{ display: none; }}
.tab-panel.active {{ display: block; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 4px 0 20px; }}
.tile {{ background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
.tile-label {{ color: var(--text-secondary); font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }}
.tile-value {{ font-size: 24px; font-weight: 600; letter-spacing: -0.02em; margin: 4px 0 2px; font-variant-numeric: tabular-nums; }}
.tile-sub {{ color: var(--muted); font-size: 12px; }}
.grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 16px; }}
.card {{ background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 18px 20px 20px; margin-bottom: 16px; }}
.card h2 {{ font-size: 15px; margin: 0 0 2px; }}
.note {{ color: var(--text-secondary); font-size: 12.5px; margin: 0 0 14px; }}
.bars {{ display: flex; flex-direction: column; gap: 8px; }}
.row {{ display: grid; grid-template-columns: 230px 1fr 150px; align-items: center; gap: 10px; border-radius: 6px; outline: none; }}
.row:hover, .row:focus-visible {{ background: var(--track); }}
.row-label {{ color: var(--text-secondary); font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.row-track {{ background: var(--track); border-radius: 0 4px 4px 0; height: 16px; }}
.row-fill {{ height: 16px; border-radius: 0 4px 4px 0; min-width: 3px; }}
.row-value {{ font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; text-align: right; }}
.row-sub {{ display: block; font-weight: 400; color: var(--muted); font-size: 11.5px; }}
.linechart {{ width: 100%; height: auto; overflow: visible; }}
.grid {{ stroke: var(--grid); stroke-width: 1; }}
.axis {{ stroke: var(--axis); stroke-width: 1; }}
.tick {{ fill: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }}
.series {{ fill: none; stroke: var(--series-1); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }}
.series-2 {{ fill: none; stroke: var(--series-2); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }}
.crosshair {{ stroke: var(--axis); stroke-width: 1; stroke-dasharray: 3 3; }}
.hit {{ fill: transparent; }}
.legend-row {{ display: flex; gap: 18px; margin-top: 10px; flex-wrap: wrap; }}
.legend-item {{ display: inline-flex; align-items: center; gap: 6px; color: var(--text-secondary); font-size: 12.5px; }}
.swatch {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; }}
details {{ margin-top: 8px; }}
summary {{ cursor: pointer; color: var(--text-secondary); font-size: 13px; padding: 6px 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 12px 0 4px; font-size: 12.5px; }}
caption {{ text-align: left; color: var(--text-secondary); font-weight: 600; padding: 6px 0; }}
th, td {{ text-align: right; padding: 6px 10px; border-bottom: 1px solid var(--grid); font-variant-numeric: tabular-nums; white-space: nowrap; }}
th:first-child, td:first-child {{ text-align: left; font-variant-numeric: normal; }}
th {{ color: var(--muted); font-weight: 500; }}
.table-scroll {{ overflow-x: auto; }}
footer {{ color: var(--muted); font-size: 12px; margin-top: 24px; }}
#tip {{
  position: fixed; pointer-events: none; opacity: 0; transition: opacity .1s;
  background: var(--text-primary); color: var(--surface-1);
  padding: 6px 9px; border-radius: 6px; font-size: 12px; white-space: nowrap; z-index: 10;
}}
@media (max-width: 640px) {{ .row {{ grid-template-columns: 140px 1fr 100px; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Fintech Lease-to-Own Data Platform</h1>
    <p class="sub">A synthetic lease-to-own financing dataset -- {num(SUMMARY['applications'])}
      applications, {num(SUMMARY['leases'])} funded leases, and {num(SUMMARY['payments'])} scheduled
      payments across {len(RETAILERS)} retail partners -- run through a full S3 → Python ETL →
      Snowflake-style warehouse → datamart pipeline. This page is the Power BI stand-in described in
      <code>POWERBI_BUILD_GUIDE.md</code>; the same 5 datamarts back both.</p>
    <p class="banner"><strong>Synthetic data.</strong> Every customer, retailer, application, lease,
      and payment is generated by <code>src/generate_data.py</code> for portfolio purposes -- no real
      lender, retailer, or consumer is represented. The point of this project is the data-engineering
      pipeline (ingestion, validation, warehouse modeling, datamarts), not a claim about any real
      company's book of business.</p>
  </header>

  <div class="tabbar" role="tablist">
    <button class="tab-btn active" data-tab="tab1" role="tab" aria-selected="true">Executive Overview</button>
    <button class="tab-btn" data-tab="tab2" role="tab" aria-selected="false">Risk</button>
    <button class="tab-btn" data-tab="tab3" role="tab" aria-selected="false">Retailers</button>
    <button class="tab-btn" data-tab="tab4" role="tab" aria-selected="false">Data Quality</button>
  </div>

  <div class="tab-panel active" id="tab1">{tab1}</div>
  <div class="tab-panel" id="tab2">{tab2}</div>
  <div class="tab-panel" id="tab3">{tab3}</div>
  <div class="tab-panel" id="tab4">{tab4}</div>

  <footer>Built from <code>dashboard_data.json</code> by <code>build_dashboard.py</code> ·
    datamarts defined in <code>sql/marts/</code> · pipeline in <code>src/pipeline.py</code> ·
    source data in <code>datamart_exports/</code> and <code>fintech_powerbi_source.xlsx</code>.</footer>
</div>
<div id="tip" role="status"></div>
<script>
(function () {{
  var tip = document.getElementById('tip');
  function show(e, text) {{
    tip.textContent = text;
    tip.style.opacity = '1';
    var x = e.clientX + 14, y = e.clientY + 14;
    var r = tip.getBoundingClientRect();
    if (x + r.width > window.innerWidth - 8) x = e.clientX - r.width - 14;
    if (y + r.height > window.innerHeight - 8) y = e.clientY - r.height - 14;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
  }}
  function hide() {{ tip.style.opacity = '0'; }}

  document.querySelectorAll('[data-tip]').forEach(function (el) {{
    el.addEventListener('mousemove', function (e) {{ show(e, el.getAttribute('data-tip')); }});
    el.addEventListener('mouseleave', hide);
    el.addEventListener('focus', function () {{
      var b = el.getBoundingClientRect();
      show({{ clientX: b.left + b.width / 2, clientY: b.top }}, el.getAttribute('data-tip'));
    }});
    el.addEventListener('blur', hide);
  }});

  document.querySelectorAll('.linechart').forEach(function (svg) {{
    var cross = svg.querySelector('.crosshair');
    if (!cross) return;
    svg.querySelectorAll('.hit[data-x]').forEach(function (h) {{
      h.addEventListener('mouseenter', function () {{
        var x = h.getAttribute('data-x');
        cross.setAttribute('x1', x); cross.setAttribute('x2', x);
        cross.style.opacity = '1';
      }});
    }});
    svg.addEventListener('mouseleave', function () {{ cross.style.opacity = '0'; }});
  }});

  var tabs = document.querySelectorAll('.tab-btn');
  tabs.forEach(function (btn) {{
    btn.addEventListener('click', function () {{
      tabs.forEach(function (b) {{ b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); }});
      document.querySelectorAll('.tab-panel').forEach(function (p) {{ p.classList.remove('active'); }});
      btn.classList.add('active');
      btn.setAttribute('aria-selected', 'true');
      document.getElementById(btn.getAttribute('data-tab')).classList.add('active');
    }});
  }});
}})();
</script>
</body>
</html>
"""

with open("dashboard.html", "w") as f:
    f.write(html)

print("Wrote dashboard.html")
