#!/usr/bin/env python3
"""Compare income-statement R&D lines against company-wide R&D totals. Python 3.9+, requests only."""
import os, sys, time, requests

URL, GAP, last = "https://api.zenithcode.net/stable/income-statement", 6.5, 0.0  # under 10 req/min (Free)
DEFAULT_COMPANIES = [
    ("7974", "Nintendo"), ("6501", "Hitachi"), ("6861", "Keyence"), ("6954", "FANUC"),
    ("4063", "Shin-Etsu Chemical"), ("4568", "Daiichi Sankyo"), ("4519", "Chugai"), ("8035", "Tokyo Electron"),
]
NAMES = dict(DEFAULT_COMPANIES)

def fetch_annual(symbol, key, limit=2):
    """Return (rows newest first, problem). Network errors, 404, or one 429 never raise."""
    global last
    for attempt in range(2):
        time.sleep(max(0.0, last + GAP - time.time())); last = time.time()
        try:
            r = requests.get(URL, headers={"x-api-key": key}, timeout=20,
                             params={"symbol": symbol, "period": "annual", "limit": limit})
        except requests.RequestException as e:
            return [], f"network error ({type(e).__name__})"
        if r.status_code != 429 or attempt: break
        time.sleep(float(r.headers.get("Retry-After", 30)))
    if r.status_code == 404: return [], "no data"
    if not r.ok: return [], f"HTTP {r.status_code}"
    rows = r.json()
    if not isinstance(rows, list) or not rows: return [], "no data"
    return rows, None

def fmt_b(v, missing="—"):
    return missing if v is None else f"¥{v / 1e9:,.1f}B"

def format_row(row):
    fp = row.get("fiscalPeriod") or "—"
    std = f"({row.get('accountingStandard') or '—'})"
    rev = row.get("revenue")
    pl = row.get("researchAndDevelopmentExpenses")
    tot = row.get("researchAndDevelopmentTotal")
    src = row.get("researchAndDevelopmentTotalSource") or "—"
    share = f"{tot / rev * 100:5.2f}%" if tot is not None and rev and rev > 0 else f"{'—':>6}"
    tot_s = fmt_b(tot, "not available")
    return f"  {fp} {std:<9} P&L: {fmt_b(pl):<9} | total: {tot_s:<13} | share: {share} | source: {src}"

def report(symbol, rows):
    print(f"{symbol}  {NAMES[symbol]}" if symbol in NAMES else symbol)
    for row in rows:
        print(format_row(row))

if __name__ == "__main__":
    key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
    for symbol in sys.argv[1:] or [s for s, _ in DEFAULT_COMPANIES]:
        rows, err = fetch_annual(symbol, key)
        if err: print(f"{symbol}  ({err})")
        else: report(symbol, rows)
