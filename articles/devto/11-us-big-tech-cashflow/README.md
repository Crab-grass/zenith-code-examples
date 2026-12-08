# 5 years of Big Tech cash flow and CapEx, in Python

Code for the dev.to article *A free US stock cash flow API: charting 5 years of Big Tech CapEx and free cash flow in 30 lines of Python*.

![Operating cash flow and CapEx over 5 years](ocf-capex-5y.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/11-us-big-tech-cashflow/us_big_tech_cashflow.py                # the article's 8 tickers
python3 articles/devto/11-us-big-tech-cashflow/us_big_tech_cashflow.py MSFT NVDA      # your own tickers
```

For each ticker the script calls `/stable/cash-flow-statement` and `/stable/balance-sheet-statement` (`market=US&period=annual`), keeps the `FY` rows, and prints the latest operating cash flow, CapEx, free cash flow, liabilities-to-assets ratio, and five years of CapEx as a share of operating cash flow. It waits 12.5 seconds between tickers (two requests each) to stay under the Free plan's 10 requests per minute.

What it handles:

- CapEx is reported as a negative number; the ratio uses its absolute value.
- Joins the balance sheet to the cash flow row by the same fiscal `date`, so mismatched fiscal calendars do not mix years.
- Prints `reportedCurrency` and flags fiscal years that are not 12 months long (`durationMonths`).
- A ticker with no data (HTTP 404) prints `no annual cash-flow data` instead of crashing; missing fields print `—`.
