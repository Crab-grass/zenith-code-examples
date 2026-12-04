# Operating and net margins for 10 US brands, in Python

Code for the dev.to article *A free US stock fundamentals API: how many cents per $1 Coca-Cola, McDonald's, Apple & 7 more keep (30 lines of Python)*.

![Where each $1 of sales goes across 10 US brands](cents.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/10-us-brand-margins/us_margins.py                 # the article's 10 tickers
python3 articles/devto/10-us-brand-margins/us_margins.py KO PEP MCD      # your own tickers
```

For each ticker the script calls `/stable/income-statement` (`market=US&period=annual`), keeps the latest five `FY` rows, and prints the latest revenue, operating margin, net margin and the five-year operating margin. It waits 6.5 seconds between tickers to stay under the Free plan's 10 requests per minute.

What it handles:

- Prints `reportedCurrency` instead of assuming USD.
- Flags fiscal years that are not 12 months long (`durationMonths`).
- A ticker with no data (HTTP 404) prints `no annual data` instead of crashing; missing fields print `—`.
