#!/usr/bin/env python3
"""Inspect Japanese income statements while handling all 5 EDINET quirks."""
import json, os, sys, time, urllib.request

BASE = "https://api.zenithcode.net/stable/income-statement"

def fetch(symbol, period, limit, key):
    url = f"{BASE}?symbol={symbol}&period={period}&limit={limit}"
    req = urllib.request.Request(url, headers={"x-api-key": key})
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)

def fmt_b(v):
    return "—" if v is None else f"¥{v / 1e9:,.1f}B"

def standalone_quarters(annual_rows, quarter_rows):
    """Derive standalone Q1..Q4 for the latest standard ~12-month FY."""
    fy = next((r for r in annual_rows if r.get("fiscalPeriodDays") and 350 <= r["fiscalPeriodDays"] <= 380), None)
    if not fy or not quarter_rows:
        return None
    fy_y, fy_m = int(fy["fiscalPeriod"][:4]), int(fy["fiscalPeriod"][5:7])
    def ym_offset(months_back):
        tot = fy_y * 12 + (fy_m - 1) - months_back
        return f"{tot // 12:04d}-{tot % 12 + 1:02d}"
    by_ym = {r["fiscalPeriod"]: r for r in quarter_rows}
    q1, q2, q3 = by_ym.get(ym_offset(9)), by_ym.get(ym_offset(6)), by_ym.get(ym_offset(3))
    if not (q1 and q2 and q3):
        return None
    r1, r2, r3, rfy = q1.get("revenue"), q2.get("revenue"), q3.get("revenue"), fy.get("revenue")
    if None in (r1, r2, r3, rfy):
        return None
    return fy["fiscalPeriod"], [("Q1", r1), ("Q2", r2 - r1), ("Q3", r3 - r2), ("Q4", rfy - r3)]

def inspect(symbol, key):
    annual = fetch(symbol, "annual", 5, key)
    quarters = fetch(symbol, "quarter", 6, key)
    print(f"=== {symbol} ===")
    if not annual:
        print("  No annual income statements found.")
        return
    latest = annual[0]
    standards = sorted({r["accountingStandard"] for r in annual if r.get("accountingStandard")})
    std_note = f" [standard switched: {' / '.join(standards)}]" if len(standards) > 1 else ""
    print(f"  Latest FY : {latest['fiscalPeriod']} ({latest.get('fiscalPeriodDays')}d) | standard: {latest.get('accountingStandard')}{std_note}")
    print(f"  Line items: revenue {fmt_b(latest.get('revenue'))} | opInc {fmt_b(latest.get('operatingIncome'))} | ordInc {fmt_b(latest.get('ordinaryIncome'))}")

    days_list = [r.get("fiscalPeriodDays") for r in annual if r.get("fiscalPeriodDays")]
    if days_list and all(170 <= d <= 195 for d in days_list[:2]):
        ltm = (annual[0].get("revenue") or 0) + (annual[1].get("revenue") or 0) if len(annual) >= 2 else None
        yoy = f"{(annual[0]['revenue'] / annual[2]['revenue'] - 1) * 100:+.1f}%" if len(annual) >= 3 and annual[2].get("revenue") else "—"
        print(f"  Cadence   : SEMI-ANNUAL (6-month FYs) | last 2 periods combined: {fmt_b(ltm)} | YoY (vs 2 periods ago): {yoy}")
    else:
        for r in reversed(annual[:4]):
            d = r.get("fiscalPeriodDays")
            if d and not (350 <= d <= 380):
                ann = r["revenue"] * 365 / d if r.get("revenue") is not None else None
                print(f"  Irregular : {r['fiscalPeriod']} lasted {d}d (reported {fmt_b(r.get('revenue'))} -> 365d annualized {fmt_b(ann)})")

    sq = standalone_quarters(annual, quarters)
    if sq:
        fy_ym, parts = sq
        print(f"  Quarters  : FY {fy_ym} standalone revenue: " + " | ".join(f"{q} {fmt_b(v)}" for q, v in parts))
    elif not quarters:
        print("  Quarters  : none returned (expected for semi-annual filers)")

if __name__ == "__main__":
    key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
    for i, sym in enumerate(sys.argv[1:] or ["7974"]):
        if i > 0:
            time.sleep(12.5)  # 2 req/symbol; stays under 10 req/min on the free plan
        inspect(sym, key)
