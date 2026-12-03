#!/usr/bin/env python3
"""Join /stable/income-statement and /stable/workforce for Japanese companies."""
import json, os, sys, time, urllib.error, urllib.request

BASE = "https://api.zenithcode.net/stable"

def get(path, key):
    req = urllib.request.Request(f"{BASE}{path}", headers={"x-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        if e.code == 404: return []
        raise

def fmt_m(v):
    return "—" if v is None else f"{'-' if v < 0 else ''}¥{abs(v) / 1e6:,.1f}M"

def inspect(symbol, key):
    inc = get(f"/income-statement?symbol={symbol}&period=annual&limit=1", key)
    wf = get(f"/workforce?symbol={symbol}", key)
    if not inc or not wf:
        return print(f"{symbol:<6} no matching annual + workforce rows")
    i, w = inc[0], wf[0]
    if i.get("fiscalPeriod") != w.get("fiscalPeriod"):
        return print(f"{symbol:<6} period mismatch ({i.get('fiscalPeriod')} vs {w.get('fiscalPeriod')})")
    cons = w.get("consolidatedEmployees")
    if not cons or i.get("revenue") is None:
        return print(f"{symbol:<6} {i['fiscalPeriod']}  skipped ({i.get('nullReason') or 'missing_data'})")
    rev_pp = i["revenue"] / cons
    op_pp = i["operatingIncome"] / cons if i.get("operatingIncome") is not None else None
    share = f"{w['employees'] / cons * 100:5.1f}%" if w.get("employees") is not None else "—"
    print(f"{symbol:<6} {i['fiscalPeriod']} {i.get('accountingStandard', ''):<7} "
          f"rev/emp {fmt_m(rev_pp):>8} | op/emp {fmt_m(op_pp):>7} | "
          f"parent {share} | salary {fmt_m(w.get('averageAnnualSalary')):>7}")

if __name__ == "__main__":
    key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
    for idx, sym in enumerate(sys.argv[1:] or ["8058", "7974", "6861", "7203", "7267", "9983", "7751", "9984", "9399", "9999"]):
        if idx > 0: time.sleep(12.5)  # 2 req/symbol; stays under 10 req/min on the free plan
        inspect(sym, key)
