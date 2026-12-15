# How much of a toy company's year lands in the holidays, in Python

Code for the dev.to article *A free quarterly revenue API for US stocks: how much of a toy company's year lands in the holidays, in Python*.

![Quarterly revenue for Mattel, Hasbro, Funko and Build-A-Bear, holiday quarter in orange](eight-quarters.png)

## Run

Requires Python 3.10+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/12-us-toy-seasonality/us_holiday_quarter.py                # MAT HAS FNKO BBW
python3 articles/devto/12-us-toy-seasonality/us_holiday_quarter.py AAPL NKE TGT   # your own tickers
```

For each ticker the script calls `/stable/income-statement` twice (`market=US`, `period=quarter` and `period=annual`, 1 token each) and prints, for the two latest full fiscal years, the share of revenue in the quarter that contains December 15, the largest quarter, and the gap between the four quarters and the full year. It waits 6.5 seconds between requests to stay under the Free plan's 10 requests per minute.

What it handles:

- Finds the holiday quarter by date, not by name: it is Q4 for a December or January year-end, Q1 for Apple and Q3 for Nike.
- Uses only fiscal years with exactly four quarters, so the current, unfinished year is left out.
- Skips a year, and says so, when its quarters differ from the annual figure by more than 0.5% (for example after a restatement).
- An unknown ticker prints `no data` instead of crashing; one `429` is retried after `Retry-After`.
