#!/usr/bin/env python3
"""Compute TTM revenue across US standalone and Japanese cumulative filings. Python 3.9+, requests only."""
import datetime as dt, json, os, pathlib, sys, time, requests

URL, GAP, last = "https://api.zenithcode.net/stable/income-statement", 6.5, 0.0  # < 10 req/min (Free)
DEFAULT_SYMBOLS, Q_MONTHS, PREV_Q = ["9697", "7832", "TTWO", "RBLX"], {"Q1": 3, "Q2": 6, "Q3": 9}, {"Q2": "Q1", "Q3": "Q2", "FY": "Q3"}
ym = lambda s: int(s[:4]) * 12 + int(s[5:7])
differs = lambda rows, k: len({r.get(k) for r in rows if r.get(k)}) > 1

def fetch(symbol, period, key=None, from_dir=None):
    """Return (rows, error). Handles --from-dir, 404, empty payloads, and one 429 retry."""
    if not symbol: return [], "no data"
    if from_dir:
        p = pathlib.Path(from_dir) / f"{symbol}-{period}.json"
        payload = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    else:
        global last
        extra = {"limit": 12 if period == "quarter" else 4} if symbol[0].isdigit() else {"market": "US"}  # US rejects `limit` (400)
        for attempt in range(2):
            time.sleep(max(0.0, last + GAP - time.time())); last = time.time()
            try: r = requests.get(URL, headers={"x-api-key": key}, params={"symbol": symbol, "period": period, **extra}, timeout=20)
            except requests.RequestException as e: return [], f"network error ({type(e).__name__})"
            if r.status_code != 429 or attempt: break
            time.sleep(float(r.headers.get("Retry-After", 30)))
        if not r.ok: return [], "no data" if r.status_code == 404 else f"HTTP {r.status_code}"
        payload = r.json()
    rows = payload.get("data") if isinstance(payload, dict) else payload
    return (rows, None) if isinstance(rows, list) and rows else ([], "no data")

def standalone_quarters(quarters, annuals):
    """Convert Japanese cumulative YTD rows into 3-month quarters within the same fiscal year."""
    by_ym = {(ym(r["fiscalPeriod"]), r.get("period")): r for r in quarters if r.get("fiscalPeriod")}
    out = []
    for r in quarters + annuals:
        fp, per, rev, days = r.get("fiscalPeriod"), r.get("period"), r.get("revenue"), r.get("fiscalPeriodDays")
        if not fp or rev is None: continue
        if per == "Q1": out.append((fp, "Q1", rev))
        elif per in PREV_Q and (per != "FY" or days is None or 350 <= days <= 380):
            prev = by_ym.get((ym(fp) - 3, PREV_Q[per]))
            if prev and prev.get("revenue") is not None and prev.get("accountingStandard") == r.get("accountingStandard"):
                out.append((fp, "Q4" if per == "FY" else per, rev - prev["revenue"]))
    return sorted(out, key=lambda x: x[0], reverse=True)

def compute_ttm(quarters, annuals):
    """Compute TTM revenue for both US standalone and JP cumulative rows; return (result, reason)."""
    if not quarters: return None, "no quarterly rows"
    if "date" in quarters[0]:
        qs = sorted([r for r in quarters if r.get("date")], key=lambda r: r["date"], reverse=True)
        if len(qs) < 4: return None, "fewer than 4 quarterly rows"
        top4 = qs[:4]
        if any(r.get("revenue") is None for r in top4): return None, "missing revenue (null)"
        if any(r.get("durationMonths") != 3 for r in top4): return None, "non-3-month quarter"
        ds = [dt.date.fromisoformat(r["date"]) for r in top4]
        if any(not 75 <= (ds[i] - ds[i + 1]).days <= 110 for i in range(3)): return None, "non-consecutive quarters"
        if differs(top4, "reportedCurrency"): return None, "currency changed"
        tot = sum(r["revenue"] for r in top4)
        return {"as_of": top4[0]["date"], "currency": top4[0].get("reportedCurrency") or "?", "ttm": tot, "naive4": tot, "method": "sum4Q"}, None
    qs = sorted([r for r in quarters if r.get("fiscalPeriod")], key=lambda r: r["fiscalPeriod"], reverse=True)
    ys = sorted([r for r in (annuals or []) if r.get("fiscalPeriod") and r.get("period", "FY") == "FY"], key=lambda r: r["fiscalPeriod"], reverse=True)
    if not qs or not ys: return None, "missing annual or quarterly rows"
    fy, latest = ys[0], qs[0]
    if fy.get("fiscalPeriodDays") is not None and not 350 <= fy["fiscalPeriodDays"] <= 380: return None, "irregular fiscal year length"
    if ym(latest["fiscalPeriod"]) < ym(fy["fiscalPeriod"]):
        return (None, "missing revenue (null)") if fy.get("revenue") is None else ({"as_of": fy["fiscalPeriod"], "currency": fy.get("reportedCurrency") or "JPY", "ttm": fy["revenue"], "naive4": None, "method": "FY"}, None)
    exp = Q_MONTHS.get(latest.get("period"))
    if exp is None or ym(latest["fiscalPeriod"]) - ym(fy["fiscalPeriod"]) != exp: return None, "fiscal year-end changed or missing annual row"
    prior = next((r for r in qs if ym(r["fiscalPeriod"]) == ym(latest["fiscalPeriod"]) - 12 and r.get("period") == latest["period"]), None)
    if not prior: return None, "missing prior-year quarter"
    if latest.get("fiscalPeriodDays") and prior.get("fiscalPeriodDays") and abs(latest["fiscalPeriodDays"] - prior["fiscalPeriodDays"]) > 20: return None, "fiscal year-end changed"
    if differs((fy, latest, prior), "accountingStandard"): return None, "accounting standard changed"
    if differs((fy, latest, prior), "reportedCurrency"): return None, "currency changed"
    if any(r.get("revenue") is None for r in (fy, latest, prior)): return None, "missing revenue (null)"
    ttm = fy["revenue"] + latest["revenue"] - prior["revenue"]
    naive4 = sum(r["revenue"] for r in qs[:4]) if len(qs) >= 4 and all(r.get("revenue") is not None for r in qs[:4]) else None
    return {"as_of": latest["fiscalPeriod"], "currency": latest.get("reportedCurrency") or "JPY", "ttm": ttm, "naive4": naive4, "method": "FY+YTD-priorYTD"}, None

def fmt_m(v, ccy):
    return f"{'¥' if ccy == 'JPY' else '$' if ccy == 'USD' else ccy + ' '}{f'{v / 1e6:,.3f}'.rstrip('0').rstrip('.') or '0'}M"

if __name__ == "__main__":
    args, from_dir = sys.argv[1:], None
    if "--from-dir" in args: i = args.index("--from-dir"); from_dir = args[i + 1]; args = args[:i] + args[i + 2:]
    key = None if from_dir else (os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY or pass --from-dir."))
    for sym in args or DEFAULT_SYMBOLS:
        qs, e1 = fetch(sym, "quarter", key, from_dir); ys, e2 = fetch(sym, "annual", key, from_dir) if qs else ([], None)
        res, err = (None, e1 or e2) if (e1 or e2) else compute_ttm(qs, ys)
        if err: print(f"{sym:<5} skipped: {err}"); continue
        n4, ttm, ccy = res["naive4"], res["ttm"], res["currency"]
        extra = f" | naive4 {fmt_m(n4, ccy)} ({n4 / ttm:.2f}x)" if n4 is not None and ttm else ""
        print(f"{sym:<5} {res['as_of']:<10} TTM {fmt_m(ttm, ccy)}{extra} [{res['method']}]")
