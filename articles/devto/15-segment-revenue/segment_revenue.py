#!/usr/bin/env python3
"""Reconcile Japanese segment revenue against consolidated revenue. Python 3.9+, requests only."""
import json, os, pathlib, sys, time, requests

BASE, GAP, DEFAULT_SYMBOLS = "https://api.zenithcode.net/stable", 6.5, ["7951", "4901", "6724", "6448"]  # 10 req/min
_last_call = 0.0

def fetch(endpoint, symbol, key=None, from_dir=None):
    """Fetch JSON array from API or --from-dir; handles 404, empty, 429, and network errors."""
    if not symbol: return [], "no data"
    if from_dir:
        path = pathlib.Path(from_dir) / f"{symbol}-{'segments' if endpoint == 'segments' else 'is'}.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        return (data, None) if isinstance(data, list) and data else ([], "no data")
    global _last_call
    for attempt in range(2):
        time.sleep(max(0.0, _last_call + GAP - time.time()))
        _last_call = time.time()
        try:
            r = requests.get(f"{BASE}/{endpoint}", headers={"x-api-key": key}, params={"symbol": symbol, "period": "annual", "limit": 2}, timeout=20)
        except requests.RequestException as e:
            return [], f"network error ({type(e).__name__})"
        if r.status_code != 429 or attempt: break
        time.sleep(float(r.headers.get("Retry-After", 30)))
    if not r.ok: return [], "no data" if r.status_code == 404 else f"HTTP {r.status_code}"
    data = r.json()
    return (data, None) if isinstance(data, list) and data else ([], "no data")

def fmt_m(val, signed=False):
    m = val / 1e6
    s = f"{abs(m):,.0f}" if abs(m - round(m)) < 1e-6 else f"{abs(m):,.3f}".rstrip("0").rstrip(".")
    return f"{'-' if val < 0 else '+' if signed and val > 0 else ''}¥{s}M"

def reconcile(seg_rows, is_rows, metric=None):
    """Sum business + adjustment rows for one metric and check against consolidated revenue."""
    if not seg_rows or not is_rows: return None, "no data"
    seg = seg_rows[0]
    items, fp = seg.get("items") or [], seg.get("fiscalPeriod")
    if not items: return None, seg.get("note") or "no segment items"
    inc = next((r for r in is_rows if fp and r.get("fiscalPeriod") == fp and r.get("period", "FY") == "FY"), None)
    if not inc: return None, f"period mismatch ({fp})"
    consolidated = inc.get("revenue")
    if consolidated is None: return None, "missing consolidated revenue (null)"
    chosen = metric or next((m for m in ("net_sales_total", "net_sales_external") if any(i.get("metric") == m for i in items)), None)
    rows = [i for i in items if i.get("metric") == chosen] if chosen else []
    if not rows: return None, f"no revenue metric ({metric})" if metric else "no revenue metric"
    mult = seg.get("unitMultiplier") or 1
    biz = [i for i in rows if i.get("role") is None and not i.get("isTotal")]
    adjs = [i for i in rows if i.get("role") == "adjustment"]
    if not biz: return None, "no business segment rows"
    if any(i.get("value") is None for i in biz + adjs): return None, "missing segment value (null)"
    naive_all = sum(i["value"] for i in rows if i.get("value") is not None) * mult
    biz_sum = sum(i["value"] for i in biz) * mult
    adj_sum = sum(i["value"] for i in adjs) * mult if adjs else None
    reconciled = biz_sum + (adj_sum if adj_sum is not None else 0)
    diff, tol = reconciled - consolidated, len(biz) * mult
    if abs(diff) > tol:
        return None, f"diff {fmt_m(diff, True)} exceeds ±{fmt_m(tol)} tolerance" + (" (no adjustment row)" if adj_sum is None else "")
    return {"fp": fp, "metric": chosen, "mult": mult, "n_biz": len(biz), "naive_all": naive_all,
            "biz_sum": biz_sum, "adj_sum": adj_sum, "reconciled": reconciled,
            "consolidated": consolidated, "diff": diff, "tol": tol}, None

if __name__ == "__main__":
    args, from_dir = sys.argv[1:], None
    if "--from-dir" in args:
        i = args.index("--from-dir")
        from_dir, args = args[i + 1], args[:i] + args[i + 2:]
    key = None if from_dir else (os.environ.get("ZENITH_API_KEY") or sys.exit("Set ZENITH_API_KEY or pass --from-dir."))
    for sym in args or DEFAULT_SYMBOLS:
        s_rows, e1 = fetch("segments", sym, key, from_dir)
        i_rows, e2 = fetch("income-statement", sym, key, from_dir) if s_rows else ([], None)
        res, err = (None, e1 or e2) if (e1 or e2) else reconcile(s_rows, i_rows)
        if err:
            print(f"{sym:<5} skipped: {err}")
        else:
            ratio = f" ({res['naive_all'] / res['consolidated']:.2f}x)" if res["consolidated"] else ""
            adj = fmt_m(res["adj_sum"]) if res["adj_sum"] is not None else "none"
            print(f"{sym:<5} {res['fp']} [{res['metric']}] all {fmt_m(res['naive_all'])}{ratio} | biz {fmt_m(res['biz_sum'])} | adj {adj} | sum {fmt_m(res['reconciled'])} vs {fmt_m(res['consolidated'])} (diff {fmt_m(res['diff'], True)})")
