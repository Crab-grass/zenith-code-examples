"""--cache, earnings and dividends. Synthetic data only; no network."""
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import zenith_examples
from zenith_examples import (Rows, ZenithError, cache_key, cached, demo_requester, more_rows_note, request_rows,
                             run_example, table_rows, write_csv)


class CacheTests(unittest.TestCase):
    def test_reuses_identical_requests_and_never_stores_the_key(self):
        requester = Mock(return_value=[{"v": 1}])
        stats = {}
        with tempfile.TemporaryDirectory() as folder:
            get = cached(requester, folder, 24, stats)
            self.assertEqual(get("/quote", {"symbol": "DEMO"}, "secret-key"), [{"v": 1}])
            self.assertEqual(get("/quote", {"symbol": "DEMO"}, "secret-key"), [{"v": 1}])
            get("/quote", {"symbol": "OTHER"}, "secret-key")
            saved = "".join(p.read_text(encoding="utf-8") for p in Path(folder).iterdir())
        self.assertEqual(requester.call_count, 2)
        self.assertEqual(stats, {"requested": 2, "reused": 1})
        self.assertNotIn("secret-key", saved)

    def test_expired_and_broken_files_are_refetched(self):
        requester = Mock(return_value=[])
        with tempfile.TemporaryDirectory() as folder:
            get = cached(requester, folder, 1)
            get("/quote", {"symbol": "DEMO"}, "k")
            file = Path(folder) / (cache_key("/quote", {"symbol": "DEMO"}) + ".json")
            data = json.loads(file.read_text(encoding="utf-8"))
            data["savedAt"] -= 7200
            file.write_text(json.dumps(data), encoding="utf-8")
            get("/quote", {"symbol": "DEMO"}, "k")
            file.write_text("{broken", encoding="utf-8")
            get("/quote", {"symbol": "DEMO"}, "k")
        self.assertEqual(requester.call_count, 3)

    def test_errors_are_not_cached(self):
        requester = Mock(side_effect=[ZenithError("HTTP 429."), []])
        with tempfile.TemporaryDirectory() as folder:
            get = cached(requester, folder)
            with self.assertRaises(ZenithError):
                get("/quote", {"symbol": "DEMO"}, "k")
            self.assertEqual(os.listdir(folder) if os.path.isdir(folder) else [], [])
            self.assertEqual(get("/quote", {"symbol": "DEMO"}, "k"), [])

    def test_key_matches_javascript(self):
        # Same value as cacheKey() in javascript/zenith-examples.mjs (see JS test).
        self.assertEqual(cache_key("/search-name", {"query": "トヨタ 自動車", "limit": 10}),
                         "337feba986e4f77b26dc8cff0edb4af38df5e0cf0b34c2402d5da8f7e5087900")


# A synthetic market of 201 companies in API order; 9999 is the last one.
MARKET = [{"symbol": str(1000 + i), "reportDate": "2025-05-09", "estimateEps": None, "surpriseRate": None}
          for i in range(200)]
MARKET.append({"symbol": "9999", "reportDate": "2025-05-14", "estimateEps": None, "surpriseRate": None})


def market_requester(path, params, api_key):
    rows = [r for r in MARKET if params.get("symbol") in (None, r["symbol"])]
    end = params.get("offset", 0) + params["limit"]
    more = end < len(rows)
    return Rows(rows[params.get("offset", 0):end], more, end if more else None)


class EarningsDividendsTests(unittest.TestCase):
    def test_earnings_range_filter_and_bounds(self):
        requester = Mock(return_value=[{"symbol": "BBBB"}])
        result = run_example("earnings", "", "k", "2025-04-01", "2025-06-30", requester, symbols="BBBB")
        requester.assert_called_once_with("/earnings-calendar",
                                          {"limit": 200, "from": "2025-04-01", "to": "2025-06-30", "symbol": "BBBB"},
                                          "k")
        self.assertEqual(result["earnings"], [{"symbol": "BBBB"}])
        run_example("earnings", "", "k", requester=requester)
        self.assertEqual(requester.call_args.args[1], {"limit": 200})  # API defaults: today ±30 days
        for start, end in [("2025-01-01", "2025-12-31"), ("2025-04-01", None), ("2025-05-01", "2025-04-01")]:
            with self.assertRaises(ZenithError):
                run_example("earnings", "", "k", start, end, Mock())
        with self.assertRaises(ZenithError):
            run_example("earnings", "", "k", requester=Mock(), limit=501)

    def test_symbol_after_row_200_is_found(self):
        requester = Mock(side_effect=market_requester)
        result = run_example("earnings", "", "k", requester=requester, symbols="9999,1000,9999")
        self.assertEqual([r["symbol"] for r in result["earnings"]], ["9999", "1000"])
        self.assertEqual([c.args[1] for c in requester.call_args_list],
                         [{"limit": 200, "symbol": "9999"}, {"limit": 200, "symbol": "1000"}])
        self.assertEqual((result["symbols"], result["truncated"], result["nextOffset"]),
                         (["9999", "1000"], False, None))

    def test_whole_market_reports_remaining_rows(self):
        requester = Mock(side_effect=market_requester)
        first = run_example("earnings", "", "k", requester=requester)
        requester.assert_called_once()
        self.assertEqual((len(first["earnings"]), first["truncated"], first["nextOffset"]), (200, True, 200))
        self.assertIn("more rows remain", more_rows_note(first))
        self.assertIn("--offset 200", more_rows_note(first))
        rest = run_example("earnings", "", "k", requester=requester, offset=200)
        self.assertEqual([r["symbol"] for r in rest["earnings"]], ["9999"])
        self.assertEqual((rest["truncated"], rest["nextOffset"]), (False, None))
        self.assertIsNone(more_rows_note(rest))
        for options in ({"offset": -1}, {"offset": 1, "symbols": "9999"}):
            requester = Mock()
            with self.assertRaises(ZenithError):
                run_example("earnings", "", "k", requester=requester, **options)
            requester.assert_not_called()

    def test_symbols_report_remaining_rows_without_an_offset(self):
        result = run_example("earnings", "", "demo", requester=demo_requester, symbols="DEMOB,DEMOA", limit=1)
        self.assertEqual([r["symbol"] for r in result["earnings"]], ["DEMOB", "DEMOA"])
        self.assertEqual((result["truncated"], result["nextOffset"]), (True, None))
        self.assertIn("more rows remain", more_rows_note(result))

    def test_truncation_headers_are_read(self):
        for headers, expected in (({"X-Truncated": "true", "X-Next-Offset": "200"}, (True, 200)),
                                  ({"X-Truncated": "true"}, (True, None)), ({}, (False, None))):
            response = io.BytesIO(b'[{"symbol": "9999"}]')
            response.headers = Message()
            for name, value in headers.items():
                response.headers[name.lower()] = value  # Header names are case-insensitive.
            opener = Mock()
            opener.open.return_value = response
            rows = request_rows("/earnings-calendar", {"limit": 200}, "test-only", opener)
            self.assertEqual(rows, [{"symbol": "9999"}])
            self.assertEqual((rows.truncated, rows.next_offset), expected)

    def test_cache_keeps_the_truncation_mark(self):
        requester = Mock(side_effect=market_requester)
        with tempfile.TemporaryDirectory() as folder:
            get = cached(requester, folder)
            for _ in range(2):
                result = run_example("earnings", "", "k", requester=get)
                self.assertEqual((result["truncated"], result["nextOffset"]), (True, 200))
            self.assertEqual(requester.call_count, 1)
            file = next(Path(folder).iterdir())
            saved = json.loads(file.read_text(encoding="utf-8"))
            del saved["truncated"], saved["nextOffset"]  # As written by older versions.
            file.write_text(json.dumps(saved), encoding="utf-8")
            self.assertTrue(run_example("earnings", "", "k", requester=get)["truncated"])
            self.assertEqual(requester.call_count, 2)

    def test_null_estimates_stay_in_json_but_not_in_csv(self):
        result = run_example("earnings", "", "demo", requester=demo_requester)
        self.assertEqual(len(result["earnings"]), 4)
        for row in result["earnings"]:
            self.assertIsNone(row["estimateEps"])
            self.assertIsNone(row["surpriseRate"])
        fields, rows = table_rows(result)
        self.assertEqual(fields, ("symbol", "reportDate", "fiscalDate", "beforeAfterMarket", "actualEps",
                                  "retrievedAt"))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "earnings.csv"
            write_csv(str(file), fields, rows)
            with open(file, encoding="utf-8-sig", newline="") as saved:
                table = list(csv.DictReader(saved))
        self.assertEqual([r["symbol"] for r in table], ["DEMOC", "DEMOB", "DEMOA", "DEMOA"])
        self.assertEqual((table[2]["actualEps"], table[3]["actualEps"]), ("10.25", ""))

    def test_cli_prints_one_line_when_rows_remain(self):
        for limit, count in (("2", 1), ("4", 0)):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "argv", ["x", "earnings", "--demo", "--limit", limit]), \
                    patch("sys.stderr", err), patch("sys.stdout", out):
                self.assertEqual(zenith_examples.main(), 0)
            self.assertEqual(err.getvalue().count("more rows remain"), count)
            self.assertEqual(json.loads(out.getvalue())["truncated"], count == 1)

    def test_dividends_request_and_demo_rows(self):
        requester = Mock(return_value=[])
        run_example("dividends", "DEMO", "k", requester=requester)
        requester.assert_called_once_with("/dividends", {"symbol": "DEMO", "limit": 40}, "k")
        rows = run_example("dividends", "DEMOA", "demo", requester=demo_requester)["dividends"]
        self.assertEqual(rows[0]["forecastOrActual"], "forecast")
        self.assertEqual({r["dividendType"] for r in rows}, {"annual", "final", "interim"})
        fields, table = table_rows({"retrievedAt": "x", "dividends": rows})
        self.assertEqual(fields[0], "symbol")
        self.assertIsNone(table[0]["exDividendDate"])

    def test_demo_earnings_by_date(self):
        result = run_example("earnings", "", "demo", "2025-04-01", "2025-06-30", demo_requester)
        self.assertEqual([r["symbol"] for r in result["earnings"]], ["DEMOB", "DEMOA"])


class CliCacheTests(unittest.TestCase):
    def test_cli_reports_cache_use(self):
        with tempfile.TemporaryDirectory() as folder:
            for expected in ("0 reused, 3 requested", "3 reused, 0 requested"):
                err = io.StringIO()
                argv = ["x", "statements", "--symbol", "DEMOA", "--demo", "--cache", folder]
                with patch.object(sys, "argv", argv), patch("sys.stderr", err), patch("sys.stdout", io.StringIO()):
                    self.assertEqual(zenith_examples.main(), 0)
                self.assertIn(expected, err.getvalue())


if __name__ == "__main__":
    unittest.main()
