#!/usr/bin/env python3
"""Fetch 5 years of US cash flow and balance sheet data for Big Tech."""
import os, sys, time, requests

BASE = "https://api.zenithcode.net/stable"
TICKERS = ["AAPL", "NVDA", "GOOGL", "MSFT", "META", "AMZN", "TSLA", "ORCL"]

def fetch_fy(path, ticker, key):
    r = requests.get(f"{BASE}/{path}", params={"symbol": ticker, "market": "US", "period": "annual"}, headers={"x-api-key": key}, timeout=20)
    if r.status_code == 404: return []
    r.raise_for_status()
    rows = [row for row in (r.json().get("data") or []) if row.get("period") == "FY"]
    return sorted(rows, key=lambda row: row.get("date") or "", reverse=True)

def fmt_b(v): return "—" if v is None else f"{v / 1e9:,.1f}B"
def capex_pct(capex, ocf): return "—" if capex is None or not ocf or ocf <= 0 else f"{abs(capex) / ocf * 100:.1f}%"

key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
for i, ticker in enumerate(sys.argv[1:] or TICKERS):
    if i > 0: time.sleep(12.5)  # 2 req/ticker; stays under 10 req/min on the free plan
    cf = fetch_fy("cash-flow-statement", ticker, key)[:5]
    if not cf: print(f"{ticker:<5} no annual cash-flow data"); continue
    bs = {row["date"]: row for row in fetch_fy("balance-sheet-statement", ticker, key)}
    c0, b0 = cf[0], bs.get(cf[0].get("date"), {})
    ta, tl = b0.get("totalAssets"), b0.get("totalLiabilities")
    liab = "—" if None in (ta, tl) or not ta else f"{tl / ta * 100:.1f}%"
    hist = " -> ".join(capex_pct(r.get("capitalExpenditure"), r.get("operatingCashFlow")) for r in reversed(cf))
    ccy = c0.get("reportedCurrency") or "?"
    note = "" if c0.get("durationMonths") == 12 else f" ({c0.get('durationMonths')}m)"
    print(f"{ticker:<5} {c0.get('date', '—')} {ccy}{note} | OCF {fmt_b(c0.get('operatingCashFlow')):>7} | CapEx {fmt_b(c0.get('capitalExpenditure')):>7} | FCF {fmt_b(c0.get('freeCashFlow')):>7} | L/A {liab:>5} | 5Y CapEx/OCF: {hist}")
