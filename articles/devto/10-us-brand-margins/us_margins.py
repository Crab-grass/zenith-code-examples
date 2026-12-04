#!/usr/bin/env python3
"""Fetch 5 years of US income statements and print operating/net margins."""
import os, sys, time, requests

URL = "https://api.zenithcode.net/stable/income-statement"
TICKERS = ["MCD", "AAPL", "KO", "PG", "DIS", "PEP", "SBUX", "NKE", "WMT", "COST"]

def fetch_fy5(ticker, key):
    r = requests.get(URL, params={"symbol": ticker, "market": "US", "period": "annual"}, headers={"x-api-key": key}, timeout=20)
    if r.status_code == 404: return []
    r.raise_for_status()
    rows = [row for row in (r.json().get("data") or []) if row.get("period") == "FY"]
    return sorted(rows, key=lambda row: row.get("date") or "", reverse=True)[:5]

def margin(num, rev):
    return "—" if num is None or not rev else f"{num / rev * 100:.1f}%"

key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
for i, ticker in enumerate(sys.argv[1:] or TICKERS):
    if i > 0: time.sleep(6.5)  # stay under 10 req/min on the free plan
    rows = fetch_fy5(ticker, key)
    if not rows:
        print(f"{ticker:<5} no annual data")
        continue
    latest = rows[0]
    rev, ccy = latest.get("revenue"), latest.get("reportedCurrency") or "?"
    rev_s = "—" if rev is None else f"{rev / 1e9:,.1f}B"
    note = "" if latest.get("durationMonths") == 12 else f" ({latest.get('durationMonths')}m)"
    hist = " -> ".join(margin(r.get("operatingIncome"), r.get("revenue")) for r in reversed(rows))
    print(f"{ticker:<5} {latest.get('date', '—')} {ccy} {rev_s:>7}{note} | op {margin(latest.get('operatingIncome'), rev):>5} | net {margin(latest.get('netIncome'), rev):>5} | 5Y op: {hist}")
