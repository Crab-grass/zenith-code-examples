#!/usr/bin/env python3
"""Line up Japanese company forecasts with actual results. Python 3.9+, requests only."""
import json, os, pathlib, sys, time, requests

BASE, GAP = "https://api.zenithcode.net/stable", 6.5  # free plan: 10 requests per minute
DEFAULT_SYMBOLS = ["7751", "7309", "6586", "6952", "7936"]
METRIC, YEARS = "operatingIncome", 5  # METRIC can also be "revenue" or "netIncome"
_last_call = 0.0

def fetch(endpoint, symbol, limit, key=None, from_dir=None, **params):
    """Return (rows, reason). Rows is [] whenever reason is set."""
    if from_dir:
        path = pathlib.Path(from_dir) / f"{symbol}-{'fc' if endpoint == 'earnings-forecast' else 'is'}.json"
        rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        return (rows, None) if isinstance(rows, list) and rows else ([], "no data")
    global _last_call
    for attempt in range(2):
        time.sleep(max(0.0, _last_call + GAP - time.time()))
        _last_call = time.time()
        try:
            r = requests.get(f"{BASE}/{endpoint}", headers={"x-api-key": key},
                             params={"symbol": symbol, "limit": limit, **params}, timeout=20)
        except requests.RequestException as e:
            return [], f"network error ({type(e).__name__})"
        if r.status_code != 429 or attempt: break
        time.sleep(float(r.headers.get("Retry-After", 30)))
    if not r.ok: return [], "no data" if r.status_code == 404 else f"HTTP {r.status_code}"
    rows = r.json()
    return (rows, None) if isinstance(rows, list) and rows else ([], "no data")

def change(new, old):
    """Percent change, or None when a value is missing or the base is not positive."""
    return None if new is None or old is None or old <= 0 else (new / old - 1) * 100

def line_up(forecasts, actuals, metric=METRIC):
    """One record per target fiscal year, newest first."""
    targets = {}
    for r in forecasts:
        if r.get("forecastFiscalPeriod") and r.get("announcedAt"):
            targets.setdefault(r["forecastFiscalPeriod"], []).append(r)
    results = {r["fiscalPeriod"]: r for r in actuals if r.get("period") == "FY"}
    table = []
    for target in sorted(targets, reverse=True):
        rows = sorted(targets[target], key=lambda r: r["announcedAt"])
        path = [(r["period"], r.get(f"{metric}Forecast")) for r in rows]
        first = next((v for p, v in path if p == "FY"), None)  # FY row = forecast for the NEXT year
        done = results.get(target)
        actual = done.get(metric) if done else None
        same_gaap = not done or rows[-1].get("accountingStandard") == done.get("accountingStandard")
        table.append({"target": target, "path": path, "first": first, "has_first": path[0][0] == "FY",
                      "actual": actual, "reported": done is not None, "same_gaap": same_gaap,
                      "vs_first": change(actual, first) if same_gaap else None,
                      "vs_last": change(actual, path[-1][1]) if same_gaap else None})
    return table

def yen(v): return "null" if v is None else f"{v / 1e9:,.1f}"
def pct(v): return "n/a" if v is None else f"{v:+.1f}%"

if __name__ == "__main__":
    args, from_dir = sys.argv[1:], None
    if "--from-dir" in args:
        i = args.index("--from-dir")
        from_dir, args = args[i + 1], args[:i] + args[i + 2:]
    key = None if from_dir else (os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY or pass --from-dir."))
    for sym in args or DEFAULT_SYMBOLS:
        fc, why = fetch("earnings-forecast", sym, 4 * (YEARS + 1), key, from_dir)
        inc, why2 = fetch("income-statement", sym, YEARS + 1, key, from_dir, period="annual") if fc else ([], None)
        if why or why2:
            print(f"{sym} skipped: {why or why2}\n"); continue
        print(f"{sym} {METRIC}, JPY billion")
        for t in line_up(fc, inc)[:YEARS + 1]:
            steps = " > ".join(f"{'start' if p == 'FY' else p} {yen(v)}" for p, v in t["path"])
            if not t["reported"]: end = "actual: not reported yet"
            else: end = f"actual {yen(t['actual'])} | vs start {pct(t['vs_first'])} | vs last {pct(t['vs_last'])}"
            note = "" if t["has_first"] else " (no start-of-year row)"
            note += "" if t["same_gaap"] else " (accounting standard changed)"
            print(f"  {t['target']}  {steps} | {end}{note}")
        print()
