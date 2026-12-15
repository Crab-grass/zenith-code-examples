#!/usr/bin/env python3
"""How much of a fiscal year's revenue lands in the holiday quarter? Python 3.10+, requests only."""
import os, sys, time, datetime as dt, requests

URL, GAP, last = "https://api.zenithcode.net/stable/income-statement", 6.5, 0.0  # under 10 calls/min (Free)

def get(symbol, period, key):
    """Return (rows newest first, problem). 404, one 429 or a network error never raise."""
    global last
    for attempt in range(2):
        time.sleep(max(0.0, last + GAP - time.time())); last = time.time()
        try:
            r = requests.get(URL, headers={"x-api-key": key}, timeout=20,
                             params={"symbol": symbol, "market": "US", "period": period})
        except requests.RequestException as e:
            return [], f"network error ({type(e).__name__})"
        if r.status_code != 429 or attempt: break
        time.sleep(float(r.headers.get("Retry-After", 30)))
    if r.status_code == 404: return [], "no data"
    if not r.ok: return [], f"HTTP {r.status_code}"
    rows = [x for x in r.json().get("data") or [] if x.get("revenue") and x.get("date")]
    return sorted(rows, key=lambda x: x["date"], reverse=True), None

day = dt.date.fromisoformat

def is_holiday(q):  # the three months that contain December 15
    end = day(q["date"])
    return any(end - dt.timedelta(days=91) < dt.date(y, 12, 15) <= end for y in (end.year - 1, end.year))

def quarters_of(year, quarters):  # the quarters that end inside this fiscal year
    end = day(year["date"])
    return [q for q in quarters if -350 < (day(q["date"]) - end).days <= 7]

def report(symbol, years, quarters, show=2):
    shown = 0
    for y in years:
        qs = quarters_of(y, quarters)
        if len(qs) != 4: continue  # a missing quarter would make every share wrong
        total, hol = sum(q["revenue"] for q in qs), [q for q in qs if is_holiday(q)]
        gap = (total / y["revenue"] - 1) * 100
        if abs(gap) > 0.5 or len(hol) != 1:
            print(f"  FY ending {y['date']}  skipped: quarters sum to {gap:+.1f}% vs the full year"); shown += 1
        else:
            top, h = max(qs, key=lambda q: q["revenue"]), hol[0]
            print(f"  FY ending {y['date']}  holiday quarter {h['period']} (ends {h['date']}) {h['revenue'] / total * 100:.1f}%"
                  f" | largest {top['period']} {top['revenue'] / total * 100:.1f}% | quarters vs full year {gap:+.2f}%")
            shown += 1
        if shown == show: return
    if not shown: print("  no fiscal year with four quarters")

if __name__ == "__main__":
    key = os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY first.")
    for symbol in sys.argv[1:] or ["MAT", "HAS", "FNKO", "BBW"]:
        quarters, p1 = get(symbol, "quarter", key)
        years, p2 = get(symbol, "annual", key) if quarters else ([], None)
        print(symbol + (f"  ({p1 or p2})" if p1 or p2 else ""))
        if quarters and years: report(symbol, years, quarters)
