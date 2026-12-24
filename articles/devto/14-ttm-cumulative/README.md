# TTM revenue for Japanese and US companies, in Python

Code for the dev.to article *Why naive Python TTM revenue scripts break across US and Japan quarterly filings*.

![Four-row sum vs. correct TTM revenue for Capcom, Bandai Namco, Take-Two and Roblox](naive-vs-ttm.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/14-ttm-cumulative/ttm_revenue.py                  # 9697 7832 TTWO RBLX
python3 articles/devto/14-ttm-cumulative/ttm_revenue.py 7974 EA          # your own codes and tickers
```

For each company the script calls `/stable/income-statement` twice (`period=quarter` and `period=annual`, 1 token each) and prints TTM revenue next to the sum of the latest four rows. It waits 6.5 seconds between requests to stay under the Free plan's 10 requests per minute. US tickers need the US Stock Data Agreement, accepted once in Settings.

To rerun without calling the API, save your own responses as `raw/<symbol>-quarter.json` and `raw/<symbol>-annual.json`, then add `--from-dir raw`. API responses are not included in this repository.

What it handles:

- Japanese quarterly rows are cumulative, so TTM is the latest full year plus the current year to date, minus the same period a year earlier. US rows are three-month quarters and are summed.
- It prints a reason and skips when a period is missing, the fiscal year-end or accounting standard changed, or revenue is `null`.
- An unknown symbol prints `no data` instead of crashing; one `429` is retried after `Retry-After`.
