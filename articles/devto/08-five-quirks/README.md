# Five quirks in Japanese income statements, in Python

Code for the dev.to article *Japan's EDGAR as JSON: 5 quirks that break naive financial analysis*.

![Nintendo (7974) FY2026-03 revenue: cumulative YTD as filed vs. standalone quarters](cumulative-vs-standalone-v1.png)

## Run

Requires Python 3.9+ (standard library only) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/08-five-quirks/five_quirks.py                  # Nintendo (7974)
python3 articles/devto/08-five-quirks/five_quirks.py 7974 9843 8951   # several codes
```

For each code the script calls `/stable/income-statement` twice (`period=annual` and `period=quarter`, 1 token each) and prints one block per company. It waits 12.5 seconds between companies to stay under the Free plan's 10 requests per minute.

What it handles:

1. **Fiscal year names**: rows are keyed by `fiscalPeriod` (the year-end month, `YYYY-MM`), not by a "FY2025" label.
2. **Cumulative quarters**: `Q2` and `Q3` are year-to-date. The script differences `Q1`/`Q2`/`Q3`/`FY` within the same fiscal year to get standalone quarters.
3. **Irregular fiscal years**: when `fiscalPeriodDays` is outside 350–380 (for example Nitori's 403-day year after changing its year-end), it prints a 365-day annualized figure.
4. **Accounting standards**: `accountingStandard` (`jgaap`, `ifrs`, `us-gaap`) is printed, and switches between years are flagged. `ordinaryIncome` is `null` under IFRS and US GAAP and is printed as `—`.
5. **Semi-annual J-REITs**: 170–195-day periods are treated as half-years. The script sums the last two for a 12-month figure and compares against two periods ago for YoY.

Unknown codes return an empty list and the script prints `No annual income statements found.`

![Nitori (9843) 403-day fiscal year and Nippon Building Fund (8951) 6-month fiscal years](irregular-and-reit-v1.png)

Data provided by ZENITH Code (sources: TDnet, EDINET and company disclosures; processed by ZENITH Code). Accuracy is not warranted, and nothing here is investment advice.
